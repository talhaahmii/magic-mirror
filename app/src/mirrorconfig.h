#pragma once

#include <QObject>
#include <QStringList>
#include <QtQml/qqmlregistration.h>

class MirrorConfig : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    QML_UNCREATABLE("Provided by the application")

    Q_PROPERTY(QString locationName READ locationName CONSTANT)
    Q_PROPERTY(double latitude READ latitude CONSTANT)
    Q_PROPERTY(double longitude READ longitude CONSTANT)
    Q_PROPERTY(bool imperial READ imperial CONSTANT)
    Q_PROPERTY(bool use24h READ use24h CONSTANT)
    Q_PROPERTY(int weatherRefreshMinutes READ weatherRefreshMinutes CONSTANT)
    Q_PROPERTY(QStringList compliments READ compliments CONSTANT)
    Q_PROPERTY(QString youtubeApiKey READ youtubeApiKey CONSTANT)

public:
    explicit MirrorConfig(QObject *parent = nullptr);

    // Returns false (and keeps defaults) if the file is missing or invalid.
    bool load(const QString &path);

    QString locationName() const { return m_locationName; }
    double latitude() const { return m_latitude; }
    double longitude() const { return m_longitude; }
    bool imperial() const { return m_imperial; }
    bool use24h() const { return m_use24h; }
    int weatherRefreshMinutes() const { return m_weatherRefreshMinutes; }
    QStringList compliments() const { return m_compliments; }
    QString youtubeApiKey() const { return m_youtubeApiKey; }

private:
    QString m_locationName = QStringLiteral("Lahore");
    double m_latitude = 31.5204;
    double m_longitude = 74.3587;
    bool m_imperial = false;
    bool m_use24h = false;
    int m_weatherRefreshMinutes = 15;
    QString m_youtubeApiKey;
    QStringList m_compliments = { QStringLiteral("Have a great day!") };
};
