import QtQuick

Item {
  id: host

  property int margin: 6
  property Item cardRoot: null
  property Item avoidRectSource: null
  property real avoidPad: 2

  Tooltip {
    id: tip
    visible: host.shown
    opacity: host.shown ? 1.0 : 0.0
    Behavior on opacity { NumberAnimation { duration: 90 } }
    z: 1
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
    if (shown) {
      tip.text = activeText
      placeTip()
    }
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

  function boardRect() {
    if (!avoidRectSource || !avoidRectSource.visible)
      return null
    var pt = avoidRectSource.mapToItem(host, 0, 0)
    return {
      x: pt.x - avoidPad,
      y: pt.y - avoidPad,
      w: avoidRectSource.width + avoidPad * 2,
      h: avoidRectSource.height + avoidPad * 2
    }
  }

  function rectsOverlap(x, y, w, h, r) {
    if (!r)
      return false
    return x < r.x + r.w && x + w > r.x && y < r.y + r.h && y + h > r.y
  }

  function fitsOnScreen(x, y) {
    var tw = tip.width
    var th = tip.height
    return x >= 2 && y >= 2 && x + tw <= host.width - 2 && y + th <= host.height - 2
  }

  function pickPlacement(candidates, board) {
    for (var i = 0; i < candidates.length; i++) {
      var c = candidates[i]
      var x = c.x
      var y = c.y
      if (x < 2)
        x = 2
      else if (x + tip.width > host.width - 2)
        x = Math.max(2, host.width - tip.width - 2)
      if (!rectsOverlap(x, y, tip.width, tip.height, board))
        return { x: Math.round(x), y: Math.round(y) }
    }
    return null
  }

  function placeTip() {
    if (!activeAnchor)
      return
    tip.text = activeText
    var pt = activeAnchor.mapToItem(host, 0, 0)
    var aw = activeAnchor.width
    var ah = activeAnchor.height
    var tw = tip.width
    var th = tip.height
    var board = boardRect()
    var cx = pt.x + (aw - tw) / 2

    var candidates = []

    if (cardRoot && activeAbove) {
      var cardPt = cardRoot.mapToItem(host, 0, 0)
      var aboveCardY = cardPt.y - th - margin
      candidates.push({ x: cx, y: aboveCardY })
      candidates.push({ x: cardPt.x - tw - margin, y: pt.y + (ah - th) / 2 })
      candidates.push({ x: cardPt.x + cardRoot.width + margin, y: pt.y + (ah - th) / 2 })
    }

    if (activeAbove) {
      candidates.push({ x: cx, y: pt.y - th - margin })
    } else {
      candidates.push({ x: cx, y: pt.y + ah + margin })
    }

    if (!activeAbove)
      candidates.push({ x: cx, y: pt.y - th - margin })

    candidates.push({ x: pt.x + aw + margin, y: pt.y + (ah - th) / 2 })
    candidates.push({ x: pt.x - tw - margin, y: pt.y + (ah - th) / 2 })

    var placed = pickPlacement(candidates, board)
    if (!placed) {
      var fallbackY = activeAbove ? Math.max(2, pt.y - th - margin) : (pt.y + ah + margin)
      if (fallbackY + th > host.height - 2)
        fallbackY = Math.max(2, pt.y - th - margin)
      placed = { x: Math.round(Math.max(2, Math.min(cx, host.width - tw - 2))), y: Math.round(fallbackY) }
    }

    tip.x = placed.x
    tip.y = placed.y
  }

  Connections {
    target: host.activeAnchor
    ignoreUnknownSignals: true
    function onXChanged() { if (host.shown) host.placeTip() }
    function onYChanged() { if (host.shown) host.placeTip() }
    function onWidthChanged() { if (host.shown) host.placeTip() }
    function onHeightChanged() { if (host.shown) host.placeTip() }
  }

  Connections {
    target: host.cardRoot
    ignoreUnknownSignals: true
    function onXChanged() { if (host.shown) host.placeTip() }
    function onYChanged() { if (host.shown) host.placeTip() }
  }
}