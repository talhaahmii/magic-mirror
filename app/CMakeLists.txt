cmake_minimum_required(VERSION 3.16)

project(magic-mirror VERSION 0.1.0 LANGUAGES CXX)

include(GNUInstallDirs)

find_package(Qt6 6.5 REQUIRED COMPONENTS Core Gui Network Qml Quick Multimedia)
qt_standard_project_setup(REQUIRES 6.5)

qt_add_executable(magic-mirror
    src/main.cpp
)

target_include_directories(magic-mirror PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)

set(MIRROR_QML_FILES
    qml/Main.qml
    qml/ClockWidget.qml
    qml/WeatherWidget.qml
    qml/ComplimentWidget.qml
    qml/YouTubePlayer.qml
)

# Place the QML files at the module root in the resource system
# (qrc:/qt/qml/MagicMirror/X.qml), next to the generated qmldir. Otherwise they
# land in a qml/ subfolder, lose the implicit import of their own module, and
# the C++ types (MirrorConfig, WeatherService) are "not a type" at runtime.
foreach(qml_file IN LISTS MIRROR_QML_FILES)
    get_filename_component(qml_alias "${qml_file}" NAME)
    set_source_files_properties("${qml_file}" PROPERTIES QT_RESOURCE_ALIAS "${qml_alias}")
endforeach()

qt_add_qml_module(magic-mirror
    URI MagicMirror
    VERSION 1.0
    SOURCES
        src/mirrorconfig.h src/mirrorconfig.cpp
        src/weatherservice.h src/weatherservice.cpp
        src/voicebridge.h src/voicebridge.cpp
        src/youtuberesolver.h src/youtuberesolver.cpp
    QML_FILES
        ${MIRROR_QML_FILES}
)

target_link_libraries(magic-mirror PRIVATE
    Qt6::Core
    Qt6::Gui
    Qt6::Network
    Qt6::Qml
    Qt6::Quick
    Qt6::Multimedia
)

install(TARGETS magic-mirror
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}
)
