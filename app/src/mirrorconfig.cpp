#include "mirrorconfig.h"

#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLoggingCategory>

Q_LOGGING_CATEGORY(lcConfig, "mirror.config")

MirrorConfig::MirrorConfig(QObject *parent)
    : QObject(parent)
{
}

bool MirrorConfig::load(const QString &path)
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) {
        qCWarning(lcConfig) << "Cannot open" << path << "- using defaults";
        return false;
    }

    QJsonParseError err;
    const QJsonDocument doc = QJsonDocument::fromJson(file.readAll(), &err);
    if (err.error != QJsonParseError::NoError || !doc.isObject()) {
        qCWarning(lcConfig) << "Invalid JSON in" << path << ":" << err.errorString();
        return false;
    }

    const QJsonObject o = doc.object();
    m_locationName = o.value("locationName").toString(m_locationName);
    m_latitude = o.value("latitude").toDouble(m_latitude);
    m_longitude = o.value("longitude").toDouble(m_longitude);
    m_imperial = o.value("units").toString() == QLatin1String("imperial");
    m_use24h = o.value("use24h").toBool(m_use24h);
    m_weatherRefreshMinutes = qMax(1, o.value("weatherRefreshMinutes").toInt(m_weatherRefreshMinutes));
    m_youtubeApiKey = o.value("youtubeApiKey").toString();

    QStringList compliments;
    for (const QJsonValue &v : o.value("compliments").toArray()) {
        if (v.isString())
            compliments << v.toString();
    }
    if (!compliments.isEmpty())
        m_compliments = compliments;

    qCInfo(lcConfig) << "Loaded" << path;
    return true;
}
