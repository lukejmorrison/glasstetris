import QtQuick
import QtQuick.Shapes

// Near-full circular rotation arrow (CCW); mirror horizontally for clockwise.
Item {
  id: root

  property color iconColor: "#ffffff"
  property bool clockwise: false
  property int iconSize: 14

  width: iconSize
  height: iconSize

  readonly property real cx: width * 0.5
  readonly property real cy: height * 0.5
  readonly property real rr: width * 0.38
  readonly property real lw: Math.max(2.0, width * 0.13)
  readonly property real startAng: Math.PI / 6
  readonly property real endAng: startAng - (5 * Math.PI) / 3
  readonly property real tipR: rr + lw * 0.45

  readonly property real tipX: cx + tipR * Math.cos(startAng)
  readonly property real tipY: cy + tipR * Math.sin(startAng)
  readonly property real tangent: startAng - Math.PI / 2
  readonly property real headLen: tipR * (width < 20 ? 0.74 : 0.64)
  readonly property real headHalf: Math.max(lw * 2.05, tipR * 0.40)
  readonly property real baseX: tipX - headLen * Math.cos(tangent)
  readonly property real baseY: tipY - headLen * Math.sin(tangent)
  readonly property real perpX: Math.cos(tangent + Math.PI / 2)
  readonly property real perpY: Math.sin(tangent + Math.PI / 2)

  transform: Scale {
    origin.x: root.width * 0.5
    origin.y: 0
    xScale: root.clockwise ? -1 : 1
  }

  Shape {
    anchors.fill: parent
    preferredRendererType: Shape.CurveRenderer
    antialiasing: true

    ShapePath {
      strokeColor: root.iconColor
      fillColor: "transparent"
      strokeWidth: root.lw
      capStyle: ShapePath.RoundCap
      joinStyle: ShapePath.RoundJoin

      startX: root.cx + root.rr * Math.cos(root.startAng)
      startY: root.cy + root.rr * Math.sin(root.startAng)
      PathArc {
        x: root.cx + root.rr * Math.cos(root.endAng)
        y: root.cy + root.rr * Math.sin(root.endAng)
        radiusX: root.rr
        radiusY: root.rr
        direction: PathArc.Counterclockwise
        useLargeArc: true
      }
    }

    ShapePath {
      fillColor: root.iconColor
      strokeColor: "transparent"

      startX: root.tipX
      startY: root.tipY
      PathLine {
        x: root.baseX + root.headHalf * root.perpX
        y: root.baseY + root.headHalf * root.perpY
      }
      PathLine {
        x: root.baseX - root.headHalf * root.perpX
        y: root.baseY - root.headHalf * root.perpY
      }
      PathLine {
        x: root.tipX
        y: root.tipY
      }
    }
  }
}