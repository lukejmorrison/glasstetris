import QtQuick

Item {
  id: root

  property alias text: label.text

  width: Math.min(label.implicitWidth + 16, 280)
  height: label.implicitHeight + 10

  Rectangle {
    anchors.fill: parent
    radius: 6
    color: Qt.rgba(0.06, 0.09, 0.14, 0.9)
    border.width: 1
    border.color: Qt.rgba(1, 1, 1, 0.2)
  }

  Text {
    id: label
    anchors.centerIn: parent
    width: parent.width - 16
    wrapMode: Text.Wrap
    horizontalAlignment: Text.AlignHCenter
    color: Qt.rgba(0.96, 0.98, 1.0, 0.94)
    font.pixelSize: 10
    font.bold: false
    renderType: Text.NativeRendering
  }

  MouseArea {
    anchors.fill: parent
    acceptedButtons: Qt.NoButton
    enabled: false
  }
}