import QtQuick 2.0;
import calamares.slideshow 1.0;

Presentation {
    id: presentation
    function nextSlide() { presentation.goToNextSlide(); }
    Timer { interval: 6000; running: presentation.activatedInCalamares; repeat: true; onTriggered: nextSlide() }
    Slide {
        Rectangle { anchors.fill: parent; color: "#0B0B0B" }
        Image { source: "logo.png"; width: 180; fillMode: Image.PreserveAspectFit; anchors.centerIn: parent; anchors.verticalCenterOffset: -40 }
        Text { anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 40
               text: "Installing VELTHON OS — light, fast and made for this laptop."; color: "#F4EFE2"; font.pixelSize: 18 }
    }
    Slide {
        Rectangle { anchors.fill: parent; color: "#0B0B0B" }
        Text { anchors.centerIn: parent; width: parent.width * 0.8; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter
               text: "The gold V in the Dock opens all your apps.\nPress Search + Space to find anything.\nDouble-click an APK to install an Android app."
               color: "#F8C400"; font.pixelSize: 20 }
    }
    Slide {
        Rectangle { anchors.fill: parent; color: "#0B0B0B" }
        Text { anchors.centerIn: parent; text: "Designed by Hany Salama"; color: "#F4EFE2"; font.pixelSize: 20 }
    }
    function onActivate() { }
    function onLeave() { }
}
