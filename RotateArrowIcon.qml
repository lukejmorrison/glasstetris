import QtQuick

// Counter-clockwise circular arrow; mirror horizontally for clockwise.
Canvas {
  id: root

  property color iconColor: "#ffffff"
  property bool clockwise: false
  property int iconSize: 14

  width: iconSize
  height: iconSize

  onIconColorChanged: requestPaint()
  onClockwiseChanged: requestPaint()
  onIconSizeChanged: requestPaint()
  onWidthChanged: requestPaint()
  onHeightChanged: requestPaint()

  onPaint: {
    var ctx = getContext("2d")
    ctx.clearRect(0, 0, width, height)
    if (width < 2 || height < 2) return

    ctx.save()
    if (clockwise) {
      ctx.translate(width, 0)
      ctx.scale(-1, 1)
    }

    var w = width
    var cx = w * 0.5
    var cy = height * 0.5
    var r = w * 0.33
    var lw = Math.max(1.5, w * 0.135)

    ctx.strokeStyle = iconColor
    ctx.fillStyle = iconColor
    ctx.lineWidth = lw
    ctx.lineCap = "round"
    ctx.lineJoin = "round"

    var start = Math.PI * 0.2
    var end = Math.PI * 1.72
    ctx.beginPath()
    ctx.arc(cx, cy, r, start, end, true)
    ctx.stroke()

    // Chevron arrowhead at arc start (direction of CCW motion)
    var tipX = cx + r * Math.cos(start)
    var tipY = cy + r * Math.sin(start)
    var tan = start - Math.PI / 2
    var wing = lw * 2.4
    var spread = 0.48

    ctx.beginPath()
    ctx.moveTo(tipX - wing * Math.cos(tan - spread), tipY - wing * Math.sin(tan - spread))
    ctx.lineTo(tipX, tipY)
    ctx.lineTo(tipX - wing * Math.cos(tan + spread), tipY - wing * Math.sin(tan + spread))
    ctx.lineWidth = lw * 1.15
    ctx.stroke()

    ctx.restore()
  }

  Component.onCompleted: requestPaint()
}