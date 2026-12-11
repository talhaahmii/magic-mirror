#include "youtuberesolver.h"

#include <QLoggingCategory>
#include <QProcess>
#include <QRegularExpression>

Q_LOGGING_CATEGORY(lcYouTube, "mirror.youtube")

namespace {
constexpr int ResolveTimeoutMs = 90000;

// Single-file streams with audio and video muxed together, capped at 480p so
// a Pi 3 can decode them in software. Format 18 is YouTube's 360p H.264/AAC MP4.
constexpr auto FormatSelector =
    "18"
    "/best[height<=480][ext=mp4][vcodec^=avc1][acodec!=none]";
}

YouTubeResolver::YouTubeResolver(QObject *parent)
    : QObject(parent)
{
    m_timeout.setSingleShot(true);
    m_timeout.setInterval(ResolveTimeoutMs);
}

YouTubeResolver::~YouTubeResolver()
{
    cancel();
}

void YouTubeResolver::resolve(const QString &videoId)
{
    cancel();

    static const QRegularExpression validId(QStringLiteral("^[A-Za-z0-9_-]{11}$"));
    if (!validId.match(videoId).hasMatch()) {
        emit failed(videoId, QStringLiteral("Invalid video id"), false);
        return;
    }

    auto *process = new QProcess(this);
    m_process = process;
    process->setProgram(QStringLiteral("yt-dlp"));
    process->setArguments({
        QStringLiteral("--no-playlist"),
        QStringLiteral("--no-warnings"),
        QStringLiteral("--js-runtimes"), QStringLiteral("quickjs:/usr/bin/qjs"),
        QStringLiteral("--extractor-args"), QStringLiteral("youtube:player_client=tv"),
        QStringLiteral("--socket-timeout"), QStringLiteral("15"),
        QStringLiteral("--format"), QString::fromLatin1(FormatSelector),
        QStringLiteral("--get-url"),
        QStringLiteral("--"),
        QStringLiteral("https://www.youtube.com/watch?v=") + videoId,
    });

    connect(process, &QProcess::errorOccurred, this, [this, process, videoId](QProcess::ProcessError error) {
        if (process != m_process || error != QProcess::FailedToStart)
            return;
        finish(videoId, QUrl(), QStringLiteral("yt-dlp is not installed"), true);
    });
    connect(process, &QProcess::finished, this, [this, process, videoId](int exitCode, QProcess::ExitStatus status) {
        if (process != m_process)
            return;
        const QString output = QString::fromUtf8(process->readAllStandardOutput()).trimmed();
        const QString errors = QString::fromUtf8(process->readAllStandardError()).trimmed();
        const QUrl url(output.section(QLatin1Char('\n'), 0, 0).trimmed());
        if (status == QProcess::NormalExit && exitCode == 0 && url.isValid()
            && url.scheme().startsWith(QLatin1String("http"))) {
            qCInfo(lcYouTube) << "yt-dlp resolved a stream URL for" << videoId;
            finish(videoId, url, QString(), false);
        } else {
            QString error = errors.section(QLatin1Char('\n'), -1).trimmed();
            if (error.isEmpty())
                error = QStringLiteral("yt-dlp exited with code %1").arg(exitCode);
            finish(videoId, QUrl(), error, false);
        }
    });

    m_timeout.disconnect(this);
    connect(&m_timeout, &QTimer::timeout, this, [this, process, videoId] {
        if (process == m_process)
            finish(videoId, QUrl(), QStringLiteral("Timed out resolving after 90 seconds"), false);
    });

    qCInfo(lcYouTube) << "Resolving" << videoId;
    process->start(QIODevice::ReadOnly);
    m_timeout.start();
    emit busyChanged();
}

void YouTubeResolver::cancel()
{
    stopProcess();
}

void YouTubeResolver::stopProcess()
{
    if (m_process) {
        m_timeout.stop();
        QProcess *process = m_process;
        m_process = nullptr;
        process->disconnect(this);
        if (process->state() != QProcess::NotRunning) {
            connect(process, &QProcess::finished, process, &QObject::deleteLater);
            process->kill();
        } else {
            process->deleteLater();
        }
        emit busyChanged();
    }
}

void YouTubeResolver::finish(const QString &videoId, const QUrl &url, const QString &error, bool fatal)
{
    stopProcess();
    if (url.isValid()) {
        qCInfo(lcYouTube) << "Resolved" << videoId;
        emit resolved(videoId, url);
    } else {
        qCWarning(lcYouTube) << "Cannot resolve" << videoId << error;
        emit failed(videoId, error, fatal);
    }
}
