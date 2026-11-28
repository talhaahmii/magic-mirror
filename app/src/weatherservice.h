#pragma once

#include <QDateTime>
#include <QNetworkAccessManager>
#include <QObject>
#include <QTimer>
#include <QtQml/qqmlregistration.h>

class MirrorConfig;

// Current weather + today's min/max from Open-Meteo (no API key required).
class WeatherService : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    QML_UNCREATABLE("Provided by the application")

    Q_PROPERTY(bool valid READ valid NOTIFY updated)
    Q_PROPERTY(double temperature READ temperature NOTIFY updated)
    Q_PROPERTY(double apparentTemperature READ apparentTemperature NOTIFY updated)
    Q_PROPERTY(double temperatureMax READ temperatureMax NOTIFY updated)
    Q_PROPERTY(double temperatureMin READ temperatureMin NOTIFY updated)
    Q_PROPERTY(double windSpeed READ windSpeed NOTIFY updated)
    Q_PROPERTY(int weatherCode READ weatherCode NOTIFY updated)
    Q_PROPERTY(bool isDay READ isDay NOTIFY updated)
    Q_PROPERTY(QDateTime lastUpdated READ lastUpdated NOTIFY updated)
    Q_PROPERTY(QString error READ error NOTIFY errorChanged)

public:
    explicit WeatherService(const MirrorConfig *config, QObject *parent = nullptr);

    bool valid() const { return m_valid; }
    double temperature() const { return m_temperature; }
    double apparentTemperature() const { return m_apparentTemperature; }
    double temperatureMax() const { return m_temperatureMax; }
    double temperatureMin() const { return m_temperatureMin; }
    double windSpeed() const { return m_windSpeed; }
    int weatherCode() const { return m_weatherCode; }
    bool isDay() const { return m_isDay; }
    QDateTime lastUpdated() const { return m_lastUpdated; }
    QString error() const { return m_error; }

public slots:
    void refresh();

signals:
    void updated();
    void errorChanged();

private:
    void handleReply(QNetworkReply *reply);
    void setError(const QString &error);

    const MirrorConfig *m_config;
    QNetworkAccessManager m_network;
    QTimer m_timer;

    bool m_valid = false;
    double m_temperature = 0;
    double m_apparentTemperature = 0;
    double m_temperatureMax = 0;
    double m_temperatureMin = 0;
    double m_windSpeed = 0;
    int m_weatherCode = -1;
    bool m_isDay = true;
    QDateTime m_lastUpdated;
    QString m_error;
};
