#include "weatherservice.h"
#include "mirrorconfig.h"

#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLoggingCategory>
#include <QNetworkReply>
#include <QUrlQuery>

Q_LOGGING_CATEGORY(lcWeather, "mirror.weather")

namespace {
constexpr int RetryIntervalMs = 60 * 1000;
}

WeatherService::WeatherService(const MirrorConfig *config, QObject *parent)
    : QObject(parent)
    , m_config(config)
{
    m_network.setTransferTimeout(20000);
    connect(&m_timer, &QTimer::timeout, this, &WeatherService::refresh);
    // Network may not be up yet at boot; first attempt shortly after start.
    QTimer::singleShot(2000, this, &WeatherService::refresh);
}

void WeatherService::refresh()
{
    QUrl url(QStringLiteral("https://api.open-meteo.com/v1/forecast"));
    QUrlQuery q;
    q.addQueryItem("latitude", QString::number(m_config->latitude(), 'f', 4));
    q.addQueryItem("longitude", QString::number(m_config->longitude(), 'f', 4));
    q.addQueryItem("current", "temperature_2m,apparent_temperature,weather_code,wind_speed_10m,is_day");
    q.addQueryItem("daily", "temperature_2m_max,temperature_2m_min");
    q.addQueryItem("forecast_days", "1");
    q.addQueryItem("timezone", "auto");
    if (m_config->imperial()) {
        q.addQueryItem("temperature_unit", "fahrenheit");
        q.addQueryItem("wind_speed_unit", "mph");
    }
    url.setQuery(q);

    QNetworkReply *reply = m_network.get(QNetworkRequest(url));
    connect(reply, &QNetworkReply::finished, this, [this, reply] { handleReply(reply); });
}

void WeatherService::handleReply(QNetworkReply *reply)
{
    reply->deleteLater();

    if (reply->error() != QNetworkReply::NoError) {
        setError(reply->errorString());
        m_timer.start(RetryIntervalMs);
        return;
    }

    const QJsonObject root = QJsonDocument::fromJson(reply->readAll()).object();
    const QJsonObject current = root.value("current").toObject();
    if (current.isEmpty()) {
        setError(QStringLiteral("Unexpected weather response"));
        m_timer.start(RetryIntervalMs);
        return;
    }

    const QJsonObject daily = root.value("daily").toObject();
    const QJsonArray maxTemperatures = daily.value("temperature_2m_max").toArray();
    const QJsonArray minTemperatures = daily.value("temperature_2m_min").toArray();
    const auto firstNumber = [](const QJsonArray &values) {
        return !values.isEmpty() && values.first().isDouble();
    };
    if (!firstNumber(maxTemperatures) || !firstNumber(minTemperatures)) {
        setError(QStringLiteral("Incomplete daily weather response"));
        m_timer.start(RetryIntervalMs);
        return;
    }

    m_temperature = current.value("temperature_2m").toDouble();
    m_apparentTemperature = current.value("apparent_temperature").toDouble();
    m_weatherCode = current.value("weather_code").toInt(-1);
    m_windSpeed = current.value("wind_speed_10m").toDouble();
    m_isDay = current.value("is_day").toInt(1) == 1;
    m_temperatureMax = maxTemperatures.first().toDouble();
    m_temperatureMin = minTemperatures.first().toDouble();
    m_lastUpdated = QDateTime::currentDateTime();
    m_valid = true;

    setError(QString());
    emit updated();
    m_timer.start(m_config->weatherRefreshMinutes() * 60 * 1000);
}

void WeatherService::setError(const QString &error)
{
    if (!error.isEmpty())
        qCWarning(lcWeather) << "Weather update failed:" << error;
    if (m_error == error)
        return;
    m_error = error;
    emit errorChanged();
}
