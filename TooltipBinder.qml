import QtQuick

Item {
  id: binder

  visible: false
  width: 0
  height: 0

  required property TooltipHost tooltipHost
  required property Item anchor
  required property string text
  property bool above: true
  property bool forceOutsideBoard: false
  required property MouseArea mouseArea

  Component.onCompleted: {
    mouseArea.hoverEnabled = true
  }

  onTextChanged: {
    if (mouseArea.containsMouse)
      tooltipHost.requestShow(anchor, text, above, forceOutsideBoard)
  }

  Connections {
    target: binder.mouseArea
    function onContainsMouseChanged() {
      if (binder.mouseArea.containsMouse)
        binder.tooltipHost.requestShow(binder.anchor, binder.text, binder.above, binder.forceOutsideBoard)
      else
        binder.tooltipHost.requestHide(binder.anchor)
    }
    function onPressed() {
      binder.tooltipHost.hideNow()
    }
  }
}