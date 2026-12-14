import QtQuick

Item {
  id: binder

  visible: false
  width: 0
  height: 0

  required property Item tooltipHost
  required property Item anchor
  required property string text
  property bool above: true
  required property MouseArea mouseArea

  Component.onCompleted: {
    mouseArea.hoverEnabled = true
  }

  Connections {
    target: binder.mouseArea
    function onContainsMouseChanged() {
      if (binder.mouseArea.containsMouse)
        binder.tooltipHost.requestShow(binder.anchor, binder.text, binder.above)
      else
        binder.tooltipHost.requestHide(binder.anchor)
    }
    function onPressed() {
      binder.tooltipHost.hideNow()
    }
  }
}