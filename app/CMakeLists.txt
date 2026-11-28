cmake_minimum_required(VERSION 3.16)

project(magic-mirror VERSION 0.1.0 LANGUAGES CXX)

include(GNUInstallDirs)

find_package(Qt6 6.5 REQUIRED COMPONENTS Core Gui Network Qml Quick)
qt_standard_project_setup(REQUIRES 6.5)

qt_add_executable(magic-mirror
    src/main.cpp
)

target_include_directories(magic-mirror PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)

qt_add_qml_module(magic-mirror
    URI MagicMirror
    VERSION 1.0
    SOURCES
        src/mirrorconfig.h src/mirrorconfig.cpp
        src/weatherservice.h src/weatherservice.cpp
    QML_FILES
        qml/Main.qml
        qml/ClockWidget.qml
        qml/WeatherWidget.qml
        qml/ComplimentWidget.qml
)

target_link_libraries(magic-mirror PRIVATE
    Qt6::Core
    Qt6::Gui
    Qt6::Network
    Qt6::Qml
    Qt6::Quick
)

install(TARGETS magic-mirror
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}
)
