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
  property bool activeForceOutsideBoard: false

  Timer {
    id: delay
    interval: 500
    repeat: false
    onTriggered: {
      if (!host.activeAnchor || !host.activeAnchor.visible)
        return
      if (!host.placeTip())
        return
      tip.text = host.activeText
      host.shown = true
    }
  }

  onActiveTextChanged: {
    if (shown) {
      tip.text = activeText
      if (!placeTip())
        hideNow()
    }
  }

  function requestShow(anchor, text, above, forceOutsideBoard) {
    if (activeAnchor !== anchor) {
      delay.stop()
      shown = false
    }
    activeAnchor = anchor
    activeText = text
    activeAbove = above
    activeForceOutsideBoard = !!forceOutsideBoard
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
    activeForceOutsideBoard = false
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

  function yOnScreen(y) {
    return y >= 2 && y + tip.height <= host.height - 2
  }

  function clampX(x) {
    if (x < 2)
      return 2
    if (x + tip.width > host.width - 2)
      return Math.max(2, host.width - tip.width - 2)
    return x
  }

  function anchorOverlapsBoard(pt, aw, ah, board) {
    if (!board)
      return false
    return rectsOverlap(pt.x, pt.y, aw, ah, board)
  }

  function pickPlacement(candidates, board) {
    for (var i = 0; i < candidates.length; i++) {
      var c = candidates[i]
      var x = clampX(c.x)
      var y = c.y
      if (!yOnScreen(y))
        continue
      if (!rectsOverlap(x, y, tip.width, tip.height, board))
        return { x: Math.round(x), y: Math.round(y) }
    }
    return null
  }

  function placeTip() {
    if (!activeAnchor)
      return false
    tip.text = activeText
    var pt = activeAnchor.mapToItem(host, 0, 0)
    var aw = activeAnchor.width
    var ah = activeAnchor.height
    var tw = tip.width
    var th = tip.height
    var board = boardRect()
    var cx = pt.x + (aw - tw) / 2
    var onOrInBoard = activeForceOutsideBoard || anchorOverlapsBoard(pt, aw, ah, board)

    var candidates = []
    var besideY = pt.y + (ah - th) / 2

    if (cardRoot) {
      var cardPt = cardRoot.mapToItem(host, 0, 0)
      var cardBottom = cardPt.y + cardRoot.height
      var belowCard = { x: cx, y: cardBottom + margin }
      var aboveCard = { x: cx, y: cardPt.y - th - margin }
      var leftCard = { x: cardPt.x - tw - margin, y: besideY }
      var rightCard = { x: cardPt.x + cardRoot.width + margin, y: besideY }

      if (onOrInBoard) {
        candidates.push(belowCard)
        candidates.push(leftCard)
        candidates.push(rightCard)
        candidates.push(aboveCard)
      } else if (activeAbove) {
        candidates.push(aboveCard)
        candidates.push(leftCard)
        candidates.push(rightCard)
        candidates.push(belowCard)
      } else {
        candidates.push(belowCard)
        candidates.push(leftCard)
        candidates.push(rightCard)
        candidates.push(aboveCard)
      }
    }

    if (activeAbove) {
      candidates.push({ x: cx, y: pt.y - th - margin })
    } else {
      candidates.push({ x: cx, y: pt.y + ah + margin })
    }

    if (!activeAbove)
      candidates.push({ x: cx, y: pt.y - th - margin })

    candidates.push({ x: pt.x + aw + margin, y: besideY })
    candidates.push({ x: pt.x - tw - margin, y: besideY })

    var placed = pickPlacement(candidates, board)
    if (!placed) {
      shown = false
      return false
    }

    tip.x = placed.x
    tip.y = placed.y
    return true
  }

  Connections {
    target: host.activeAnchor
    ignoreUnknownSignals: true
    function onXChanged() { if (host.shown) { if (!host.placeTip()) host.hideNow() } }
    function onYChanged() { if (host.shown) { if (!host.placeTip()) host.hideNow() } }
    function onWidthChanged() { if (host.shown) { if (!host.placeTip()) host.hideNow() } }
    function onHeightChanged() { if (host.shown) { if (!host.placeTip()) host.hideNow() } }
  }

  Connections {
    target: host.cardRoot
    ignoreUnknownSignals: true
    function onXChanged() { if (host.shown) { if (!host.placeTip()) host.hideNow() } }
    function onYChanged() { if (host.shown) { if (!host.placeTip()) host.hideNow() } }
  }
}