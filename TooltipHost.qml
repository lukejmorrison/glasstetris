import QtQuick

Item {
  id: host

  property int margin: 6

  Tooltip {
    id: tip
    visible: host.shown
    opacity: shown ? 1.0 : 0.0
    Behavior on opacity { NumberAnimation { duration: 90 } }
  }

  property bool shown: false
  property Item activeAnchor: null
  property string activeText: ""
  property bool activeAbove: true

  Timer {
    id: delay
    interval: 500
    repeat: false
    onTriggered: {
      if (!host.activeAnchor || !host.activeAnchor.visible)
        return
      host.placeTip()
      tip.text = host.activeText
      host.shown = true
    }
  }

  onActiveTextChanged: {
    if (shown)
      tip.text = activeText
  }

  function requestShow(anchor, text, above) {
    if (activeAnchor !== anchor) {
      delay.stop()
      shown = false
    }
    activeAnchor = anchor
    activeText = text
    activeAbove = above
    if (anchor && anchor.visible)
      delay.restart()
  }

  function requestHide(anchor) {
    if (activeAnchor !== anchor)
      return
    hideNow()
  }

  function hideNow() {
    delay.stop()
    shown = false
    activeAnchor = null
    activeText = ""
  }

  function placeTip() {
    if (!activeAnchor)
      return
    var pt = activeAnchor.mapToItem(host, 0, 0)
    var aw = activeAnchor.width
    var ah = activeAnchor.height
    var tw = tip.width
    var th = tip.height
    var x = pt.x + (aw - tw) / 2
    var y = activeAbove ? (pt.y - th - margin) : (pt.y + ah + margin)
    if (x < 2)
      x = 2
    else if (x + tw > host.width - 2)
      x = Math.max(2, host.width - tw - 2)
    if (y < 2)
      y = pt.y + ah + margin
    else if (y + th > host.height - 2)
      y = Math.max(2, pt.y - th - margin)
    tip.x = Math.round(x)
    tip.y = Math.round(y)
  }

  Connections {
    target: host.activeAnchor
    ignoreUnknownSignals: true
    function onXChanged() { if (host.shown) host.placeTip() }
    function onYChanged() { if (host.shown) host.placeTip() }
    function onWidthChanged() { if (host.shown) host.placeTip() }
    function onHeightChanged() { if (host.shown) host.placeTip() }
  }
}