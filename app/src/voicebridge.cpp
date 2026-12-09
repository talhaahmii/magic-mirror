#include "voicebridge.h"

#include <QFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLocalSocket>
#include <QLoggingCategory>

Q_LOGGING_CATEGORY(lcVoice, "mirror.voice")

namespace {
constexpr auto SocketPath = "/run/magic-mirror/voice.sock";
// How long the last exchange stays visible after a session ends before the
// screen returns to the wake-word prompt.
constexpr int TranscriptHoldMs = 4000;
}

VoiceBridge::VoiceBridge(QObject *parent)
    : QObject(parent)
{
    connect(&m_server, &QLocalServer::newConnection, this, &VoiceBridge::acceptConnection);

    m_resetTimer.setSingleShot(true);
    m_resetTimer.setInterval(TranscriptHoldMs);
    connect(&m_resetTimer, &QTimer::timeout, this, [this] { setTranscript(QString()); });

    QFile::remove(QString::fromLatin1(SocketPath));
    if (!m_server.listen(QString::fromLatin1(SocketPath))) {
        qCWarning(lcVoice) << "Cannot listen on voice socket:" << m_server.errorString();
        setStatus(QStringLiteral("Voice service unavailable"));
    }
}

VoiceBridge::~VoiceBridge()
{
    m_server.close();
    QFile::remove(QString::fromLatin1(SocketPath));
}

void VoiceBridge::acceptConnection()
{
    if (m_socket) {
        m_socket->disconnectFromServer();
        m_socket->deleteLater();
    }

    m_socket = m_server.nextPendingConnection();
    connect(m_socket, &QLocalSocket::readyRead, this, &VoiceBridge::readMessage);
    connect(m_socket, &QLocalSocket::disconnected, this, &VoiceBridge::handleDisconnect);
    m_buffer.clear();
    setStatus(QStringLiteral("Voice service connected"));
    qCInfo(lcVoice) << "Voice service connected";
}

void VoiceBridge::readMessage()
{
    m_buffer.append(m_socket->readAll());
    while (true) {
        const qsizetype newline = m_buffer.indexOf('\n');
        if (newline < 0)
            break;
        processLine(m_buffer.left(newline));
        m_buffer.remove(0, newline + 1);
    }
}

void VoiceBridge::processLine(const QByteArray &line)
{
    const QJsonDocument document = QJsonDocument::fromJson(line);
    if (!document.isObject()) {
        qCWarning(lcVoice) << "Ignoring invalid voice message" << line;
        return;
    }

    const QJsonObject message = document.object();
    const QString action = message.value(QStringLiteral("action")).toString();
    if (action == QStringLiteral("voice.ready") || action == QStringLiteral("voice.listening")) {
        // voice.ready marks the end of a session; voice.listening repeats every
        // second while waiting, so it must not keep restarting the countdown.
        setStatus(QStringLiteral("Say %1").arg(message.value(QStringLiteral("wakeWord")).toString()));
        setDucked(false);
        if (!m_transcript.isEmpty() && !m_resetTimer.isActive())
            m_resetTimer.start();
    } else if (action == QStringLiteral("voice.active")) {
        m_resetTimer.stop();
        setTranscript(QString());
        setStatus(QStringLiteral("Listening..."));
        setDucked(true);
    } else if (action == QStringLiteral("voice.transcript")) {
        m_resetTimer.stop();
        setTranscript(message.value(QStringLiteral("text")).toString());
    } else if (action == QStringLiteral("voice.error")) {
        const QString error = message.value(QStringLiteral("message")).toString();
        setStatus(QStringLiteral("Voice error"));
        // Show the reason briefly unless it would hide what the user said.
        if (m_transcript.isEmpty())
            setTranscript(error);
        qCWarning(lcVoice) << error;
    } else if (!action.isEmpty()) {
        emit commandReceived(action, message.value(QStringLiteral("query")).toString());
    }
}

void VoiceBridge::handleDisconnect()
{
    const auto *disconnectedSocket = qobject_cast<QLocalSocket *>(sender());
    if (disconnectedSocket != m_socket)
        return;
    m_socket->deleteLater();
    m_socket = nullptr;
    m_buffer.clear();
    m_resetTimer.stop();
    setTranscript(QString());
    setDucked(false);
    setStatus(QStringLiteral("Voice is not connected"));
}

void VoiceBridge::setDucked(bool ducked)
{
    if (m_ducked == ducked)
        return;
    m_ducked = ducked;
    emit commandReceived(ducked ? QStringLiteral("voice.duck") : QStringLiteral("voice.restore"),
                         QString());
}

void VoiceBridge::setStatus(const QString &status)
{
    if (m_status == status)
        return;
    m_status = status;
    emit statusChanged();
}

void VoiceBridge::setTranscript(const QString &transcript)
{
    if (m_transcript == transcript)
        return;
    m_transcript = transcript;
    emit transcriptChanged();
}
