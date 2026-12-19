/* VELTHON Setup slideshow: real VELTHON screens with a big line each, cross-fading every 7 seconds while it installs. */
import QtQuick 2.15
import calamares.slideshow 1.0

Presentation {
    id: presentation
    property int current: 0
    property var slides: ["slides/01.jpg", "slides/02.jpg", "slides/03.jpg", "slides/04.jpg",
                          "slides/05.jpg", "slides/06.jpg", "slides/07.jpg", "slides/08.jpg"]

    Timer {
        interval: 7000; repeat: true; running: presentation.activatedInCalamares
        onTriggered: presentation.current = (presentation.current + 1) % presentation.slides.length
    }

    Slide {
        Rectangle { anchors.fill: parent; color: "#0B1226" }
        Repeater {
            model: presentation.slides
            Image {
                anchors.fill: parent
                source: modelData
                fillMode: Image.PreserveAspectCrop
                asynchronous: true; smooth: true
                opacity: index === presentation.current ? 1 : 0
                scale: index === presentation.current ? 1.0 : 1.025
                Behavior on opacity { NumberAnimation { duration: 900; easing.type: Easing.InOutQuad } }
                Behavior on scale { NumberAnimation { duration: 1400; easing.type: Easing.OutCubic } }
            }
        }
        Row {   /* which slide: small dots at the bottom */
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom; anchors.bottomMargin: 18
            spacing: 8
            Repeater {
                model: presentation.slides.length
                Rectangle {
                    width: index === presentation.current ? 22 : 7; height: 7; radius: 3.5
                    color: index === presentation.current ? "#F2C230" : "#5A6688"
                    Behavior on width { NumberAnimation { duration: 400 } }
                }
            }
        }
    }

    function onActivate() { presentation.current = 0 }
    function onLeave() { }
}
