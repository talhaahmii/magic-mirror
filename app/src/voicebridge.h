#pragma once

#include <QLocalServer>
#include <QObject>
#include <QTimer>
#include <QtQml/qqmlregistration.h>

class QLocalSocket;

class VoiceBridge : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    QML_UNCREATABLE("Provided by the application")
    Q_PROPERTY(QString status READ status NOTIFY statusChanged)
    Q_PROPERTY(QString transcript READ transcript NOTIFY transcriptChanged)

public:
    explicit VoiceBridge(QObject *parent = nullptr);
    ~VoiceBridge() override;

    QString status() const { return m_status; }
    QString transcript() const { return m_transcript; }

signals:
    void statusChanged();
    void transcriptChanged();
    void commandReceived(const QString &action, const QString &query);

private slots:
    void acceptConnection();
    void readMessage();
    void handleDisconnect();

private:
    void processLine(const QByteArray &line);
    void setStatus(const QString &status);
    void setTranscript(const QString &transcript);
    void setDucked(bool ducked);

    QLocalServer m_server;
    QTimer m_resetTimer;
    QLocalSocket *m_socket = nullptr;
    QByteArray m_buffer;
    QString m_status = QStringLiteral("Voice is not connected");
    QString m_transcript;
    bool m_ducked = false;
};
