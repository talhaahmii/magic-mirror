#include <QCommandLineParser>
#include <QGuiApplication>
#include <QQmlApplicationEngine>
#include <QtWebEngineQuick/qtwebenginequickglobal.h>

#include "mirrorconfig.h"
#include "weatherservice.h"
#include "voicebridge.h"

int main(int argc, char *argv[])
{
    QtWebEngineQuick::initialize();
    QGuiApplication app(argc, argv);
    app.setApplicationName(QStringLiteral("magic-mirror"));
    app.setApplicationVersion(QStringLiteral("0.1.0"));

    QCommandLineParser parser;
    parser.addHelpOption();
    parser.addVersionOption();
    QCommandLineOption configOpt(QStringLiteral("config"),
                                 QStringLiteral("Path to config.json."),
                                 QStringLiteral("file"),
                                 QStringLiteral("/etc/magic-mirror/config.json"));
    QCommandLineOption windowedOpt(QStringLiteral("windowed"),
                                   QStringLiteral("Run in a portrait window (desktop development)."));
    parser.addOptions({ configOpt, windowedOpt });
    parser.process(app);

    MirrorConfig config;
    config.load(parser.value(configOpt));
    WeatherService weather(&config);
    VoiceBridge voice;

    QQmlApplicationEngine engine;
    engine.setInitialProperties({
        { QStringLiteral("config"), QVariant::fromValue(&config) },
        { QStringLiteral("weather"), QVariant::fromValue(&weather) },
        { QStringLiteral("voice"), QVariant::fromValue(&voice) },
        { QStringLiteral("fullscreen"), !parser.isSet(windowedOpt) },
    });
    QObject::connect(&engine, &QQmlApplicationEngine::objectCreationFailed,
                     &app, [] { QCoreApplication::exit(1); }, Qt::QueuedConnection);
    engine.loadFromModule("MagicMirror", "Main");

    return app.exec();
}
