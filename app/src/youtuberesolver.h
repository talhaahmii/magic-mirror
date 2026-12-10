#pragma once

#include <QObject>
#include <QTimer>
#include <QUrl>
#include <QtQml/qqmlregistration.h>

class QProcess;

// Resolves a progressive YouTube MP4 URL for live GStreamer playback.
class YouTubeResolver : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    Q_PROPERTY(bool busy READ busy NOTIFY busyChanged)

public:
    explicit YouTubeResolver(QObject *parent = nullptr);
    ~YouTubeResolver() override;

    bool busy() const { return m_process != nullptr; }

    Q_INVOKABLE void resolve(const QString &videoId);
    Q_INVOKABLE void cancel();

signals:
    void busyChanged();
    void resolved(const QString &videoId, const QUrl &url);
    void failed(const QString &videoId, const QString &error, bool fatal);

private:
    void finish(const QString &videoId, const QUrl &url, const QString &error, bool fatal);
    void stopProcess();

    QProcess *m_process = nullptr;
    QTimer m_timeout;
};
