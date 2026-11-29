# Builds the Smart USB Relay case in Autodesk Fusion: a base with pins the PCB drops onto,
# and a snap-on lid whose tubes clamp the board down. Run inside Fusion (Scripts and Add-Ins,
# or the Fusion MCP); it rebuilds the "Case base" and "Case lid" components in the active
# design, so change a number and re-run.
#
# Coordinates match KiCad's STEP export of hardware/ (mm, z = 0 at the PCB's bottom face):
# board x 100..160, y -130..-100. Import that STEP alongside for a visual check
# (File > Open into its own document; importing into an existing design fails). From the repo root:
#   kicad-cli pcb export step --subst-models --no-dnp --no-unspecified -f \
#     -o case/board.step "hardware/Smart USB Relay.kicad_pcb"
import adsk.core
import adsk.fusion

# Board (measured on an assembled board, 2026-11-18)
X0, X1, Y0, Y1 = 100.0, 160.0, -130.0, -100.0
PCB_T = 1.61
MODULE_TOP = 12.7  # PCB bottom to the top of the SuperMini's USB-C
TAIL = 1.5  # socket tails below the PCB (nearly flush, with margin)
HOLES = [(102.8, -102.8), (157.2, -102.8), (102.8, -127.2), (157.2, -127.2)]  # M2
USB_CY = -115.0  # both receptacles centred on the board's short edges
USB_W, USB_H = 8.94, 3.15  # receptacle body
USB_PROJ = 0.75  # how far the receptacle front sticks out past the board edge
PLUG_W, PLUG_H = 12.6, 6.8  # pocket for the cable's overmould, so the plug seats fully
VENTS_X = [129.5 + 3.0 * i for i in range(6)]  # over/under the TPS2557 and shunt
VENT_Y = (-129.0, -122.0)
VENT_W = 1.5

# Print (FDM, 0.4 mm nozzle)
WALL, FLOOR, ROOF = 2.0, 1.6, 1.6
CLR = 0.3  # board to inner wall
USB_GAP = 0.2  # around the receptacle
HEADROOM = 1.0  # above the SuperMini
STANDOFF_EXTRA = 0.8  # below the tails
POST_D = 4.4  # supports under the mounting holes
PIN_D, PIN_ABOVE, PIN_CHAMFER = 2.0, 1.0, 0.4  # locating pins through the 2.2 mm holes
TUBE_D, TUBE_BORE = 4.0, 2.5  # lid tubes that clamp the board down around each pin
PRELOAD = 0.0  # make the tubes longer (0.1-0.2) if the board rattles
LIP_T, LIP_H, FIT = 0.8, 3.0, 0.1  # base lip the lid slides over
LIP_INSET = 3.0  # lips stop short of the rounded corners, where the skirt would get thin
# Snap ridge on each long lip. It catches by SNAP - FIT; 0.3/0.15 with 20 degree flanks fell
# off (first print, 2026-11-19). Gentle top flank to slide on, steep bottom flank to hold.
SNAP, SNAP_LEN = 0.5, 30.0
SNAP_UP, SNAP_DOWN = 1.0, 0.4  # flank heights above/below the ridge's peak

# Arrow recessed into the lid top and the base floor (inside, under the board), centred, pointing
# from the input (J1, x 100) to the output, so the base's vents end up under the TPS2557
ARROW_LEN, ARROW_W, ARROW_HEAD, ARROW_DEPTH = 30.0, 1.5, 5.0, 0.6  # overall, shaft width, head

# Looks
CORNER_R = 4.0  # vertical outside corners
TOP_R, BOTTOM_R = 1.5, 1.0  # lid top edge; base bottom edge (on the bed, so keep it small)
SEAM = 0.4  # chamfer on both halves at the parting line
SLOT_R, POCKET_R = 1.5, 2.5  # USB opening and plug pocket corners

# Derived
STANDOFF = TAIL + STANDOFF_EXTRA
IX0, IX1, IY0, IY1 = X0 - CLR, X1 + CLR, Y0 - CLR, Y1 + CLR  # cavity
OX0, OX1, OY0, OY1 = IX0 - WALL, IX1 + WALL, IY0 - WALL, IY1 + WALL  # outside
Z_FLOOR_IN = -STANDOFF
Z_BOT = Z_FLOOR_IN - FLOOR
Z_SPLIT = PCB_T + USB_H / 2  # through the middle of the USB-C openings
Z_ROOF_IN = MODULE_TOP + HEADROOM
Z_TOP = Z_ROOF_IN + ROOF
CX = (X0 + X1) / 2

NEW = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
JOIN = adsk.fusion.FeatureOperations.JoinFeatureOperation
CUT = adsk.fusion.FeatureOperations.CutFeatureOperation


def cm(v):
    return v / 10.0


def val(mm):
    return adsk.core.ValueInput.createByReal(cm(mm))


def _extrude(comp, prof, body, op, start, length, negative=False):
    ext = comp.features.extrudeFeatures
    inp = ext.createInput(prof, op)
    inp.startExtent = adsk.fusion.OffsetStartDefinition.create(val(start))
    direction = adsk.fusion.ExtentDirections
    inp.setOneSideExtent(
        adsk.fusion.DistanceExtentDefinition.create(val(length)),
        direction.NegativeExtentDirection if negative else direction.PositiveExtentDirection,
    )
    if body is not None:
        inp.participantBodies = [body]
    feature = ext.add(inp)
    return feature.bodies.item(0) if op == NEW else body


def _rect(sk, p0, p1, r):
    """Rectangle between two sketch points, with corner radius r (0 for square)."""
    lines = sk.sketchCurves.sketchLines.addTwoPointRectangle(p0, p1)
    if r > 0:
        arcs = sk.sketchCurves.sketchArcs
        n = lines.count
        for i in range(n):
            a, b = lines.item(i), lines.item((i + 1) % n)
            shared = next(p for p in (a.startSketchPoint, a.endSketchPoint)
                          if p in (b.startSketchPoint, b.endSketchPoint)
                          or any(p.geometry.isEqualTo(q.geometry)
                                 for q in (b.startSketchPoint, b.endSketchPoint)))
            arcs.addFillet(a, shared.geometry, b, shared.geometry, cm(r))
    sk.isVisible = False
    return sk.profiles.item(0)


def box(comp, body, op, x0, y0, x1, y1, z0, z1, r=0.0):
    sk = comp.sketches.add(comp.xYConstructionPlane)
    prof = _rect(sk, adsk.core.Point3D.create(cm(x0), cm(y0), 0),
                 adsk.core.Point3D.create(cm(x1), cm(y1), 0), r)
    return _extrude(comp, prof, body, op, z0, z1 - z0)


def cylinder(comp, body, op, x, y, d, z0, z1):
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.sketchCurves.sketchCircles.addByCenterRadius(adsk.core.Point3D.create(cm(x), cm(y), 0), cm(d / 2))
    sk.isVisible = False
    return _extrude(comp, sk.profiles.item(0), body, op, z0, z1 - z0)


def _yz_sketch(comp):
    sk = comp.sketches.add(comp.yZConstructionPlane)
    normal = sk.xDirection.crossProduct(sk.yDirection)
    return sk, (1 if normal.x > 0 else -1)


def _yz(sk, y, z):
    return sk.modelToSketchSpace(adsk.core.Point3D.create(0, cm(y), cm(z)))


def prism_x(comp, body, op, yz_points, x0, x1):
    """Polygon in the YZ plane (model y, z), extruded along +x from x0 to x1."""
    sk, s = _yz_sketch(comp)
    pts = [_yz(sk, y, z) for y, z in yz_points]
    lines = sk.sketchCurves.sketchLines
    for a, b in zip(pts, pts[1:] + pts[:1]):
        lines.addByTwoPoints(a, b)
    sk.isVisible = False
    return _extrude(comp, sk.profiles.item(0), body, op, s * x0, x1 - x0, negative=s < 0)


def rect_x(comp, body, op, y0, z0, y1, z1, r, x0, x1):
    """Rounded rectangle in the YZ plane, extruded along +x from x0 to x1."""
    sk, s = _yz_sketch(comp)
    prof = _rect(sk, _yz(sk, y0, z0), _yz(sk, y1, z1), r)
    return _extrude(comp, prof, body, op, s * x0, x1 - x0, negative=s < 0)


def edges_at_z(body, z):
    edges = adsk.core.ObjectCollection.create()
    for edge in body.edges:
        bb = edge.boundingBox
        if abs(bb.minPoint.z - cm(z)) < 1e-4 and abs(bb.maxPoint.z - cm(z)) < 1e-4:
            edges.add(edge)
    return edges


def fillet(comp, edges, r):
    fillets = comp.features.filletFeatures
    inp = fillets.createInput()
    inp.edgeSetInputs.addConstantRadiusEdgeSet(edges, val(r), True)
    fillets.add(inp)


def chamfer(comp, edges, d):
    chamfers = comp.features.chamferFeatures
    inp = chamfers.createInput2()
    inp.chamferEdgeSets.addEqualDistanceChamferEdgeSet(edges, val(d), False)
    chamfers.add(inp)


def usb_openings(comp, body):
    """Receptacle slot through each end wall, plus the overmould pocket outside it. Each half
    gets the same cuts; the parting line runs through their middle."""
    sy0, sy1 = USB_CY - USB_W / 2 - USB_GAP, USB_CY + USB_W / 2 + USB_GAP
    sz0, sz1 = PCB_T - USB_GAP, PCB_T + USB_H + USB_GAP
    py0, py1 = USB_CY - PLUG_W / 2, USB_CY + PLUG_W / 2
    pz0, pz1 = Z_SPLIT - PLUG_H / 2, Z_SPLIT + PLUG_H / 2
    rect_x(comp, body, CUT, sy0, sz0, sy1, sz1, SLOT_R, OX0 - 1, IX0 + 1)
    rect_x(comp, body, CUT, sy0, sz0, sy1, sz1, SLOT_R, IX1 - 1, OX1 + 1)
    rect_x(comp, body, CUT, py0, pz0, py1, pz1, POCKET_R, OX0 - 1, X0 - USB_PROJ)
    rect_x(comp, body, CUT, py0, pz0, py1, pz1, POCKET_R, X1 + USB_PROJ, OX1 + 1)


def vents(comp, body, z0, z1):
    for x in VENTS_X:
        box(comp, body, CUT, x - VENT_W / 2, VENT_Y[0], x + VENT_W / 2, VENT_Y[1], z0, z1,
            r=VENT_W / 2 - 0.15)


def snap_profile(face_y, outward, height, margin):
    zc = Z_SPLIT + LIP_H / 2
    return [(face_y, zc - SNAP_DOWN - margin), (face_y + outward * height, zc),
            (face_y, zc + SNAP_UP + margin)]


def polygon_z(comp, body, op, xy_points, z0, z1):
    sk = comp.sketches.add(comp.xYConstructionPlane)
    pts = [adsk.core.Point3D.create(cm(x), cm(y), 0) for x, y in xy_points]
    lines = sk.sketchCurves.sketchLines
    for a, b in zip(pts, pts[1:] + pts[:1]):
        lines.addByTwoPoints(a, b)
    sk.isVisible = False
    return _extrude(comp, sk.profiles.item(0), body, op, z0, z1 - z0)


def arrow(comp, body, z_face):
    """Arrow recessed ARROW_DEPTH into the upward-facing face at z_face."""
    z0, z1 = z_face - ARROW_DEPTH, z_face + 0.1
    xa, xb, w, h = CX - ARROW_LEN / 2, CX + ARROW_LEN / 2, ARROW_W / 2, ARROW_HEAD
    polygon_z(comp, body, CUT, [
        (xa, USB_CY - w), (xb - h, USB_CY - w), (xb - h, USB_CY - h / 2), (xb, USB_CY),
        (xb - h, USB_CY + h / 2), (xb - h, USB_CY + w), (xa, USB_CY + w)], z0, z1)


def build_base(comp):
    body = box(comp, None, NEW, OX0, OY0, OX1, OY1, Z_BOT, Z_SPLIT, r=CORNER_R)
    body.name = "Base"
    fillet(comp, edges_at_z(body, Z_BOT), BOTTOM_R)
    chamfer(comp, edges_at_z(body, Z_SPLIT), SEAM)
    # Lip on the long walls only: on the ends it would block the receptacles as the board drops in.
    lx0, lx1 = IX0 + LIP_INSET, IX1 - LIP_INSET
    box(comp, body, JOIN, lx0, IY0 - LIP_T, lx1, IY0 + 0.01, Z_SPLIT - 0.01, Z_SPLIT + LIP_H)
    box(comp, body, JOIN, lx0, IY1 - 0.01, lx1, IY1 + LIP_T, Z_SPLIT - 0.01, Z_SPLIT + LIP_H)
    box(comp, body, CUT, IX0, IY0, IX1, IY1, Z_FLOOR_IN, Z_SPLIT + LIP_H + 1)
    pin_top = PCB_T + PIN_ABOVE
    for x, y in HOLES:
        cylinder(comp, body, JOIN, x, y, POST_D, Z_FLOOR_IN - 0.01, 0)
        cylinder(comp, body, JOIN, x, y, PIN_D, -0.01, pin_top)
    tips = adsk.core.ObjectCollection.create()
    for edge in body.edges:
        geo = edge.geometry
        if (isinstance(geo, adsk.core.Circle3D) and abs(geo.radius - cm(PIN_D / 2)) < 1e-4
                and abs(geo.center.z - cm(pin_top)) < 1e-4):
            tips.add(edge)
    chamfer(comp, tips, PIN_CHAMFER)
    for face, out in ((IY0 - LIP_T, -1), (IY1 + LIP_T, 1)):
        prism_x(comp, body, JOIN, snap_profile(face + out * -0.01, out, SNAP + 0.01, 0.0),
                CX - SNAP_LEN / 2, CX + SNAP_LEN / 2)
    usb_openings(comp, body)
    vents(comp, body, Z_BOT - 0.1, Z_FLOOR_IN + 0.1)
    arrow(comp, body, Z_FLOOR_IN)
    return body


def build_lid(comp):
    body = box(comp, None, NEW, OX0, OY0, OX1, OY1, Z_SPLIT, Z_TOP, r=CORNER_R)
    body.name = "Lid"
    fillet(comp, edges_at_z(body, Z_TOP), TOP_R)
    chamfer(comp, edges_at_z(body, Z_SPLIT), SEAM)
    box(comp, body, CUT, IX0, IY0, IX1, IY1, Z_SPLIT - 1, Z_ROOF_IN)
    # Recess for the base lip, and a groove for its snap ridge.
    rx0, rx1 = IX0 + LIP_INSET - FIT, IX1 - LIP_INSET + FIT
    rz = Z_SPLIT + LIP_H + FIT
    box(comp, body, CUT, rx0, IY0 - LIP_T - FIT, rx1, IY0 + 0.01, Z_SPLIT - 1, rz)
    box(comp, body, CUT, rx0, IY1 - 0.01, rx1, IY1 + LIP_T + FIT, Z_SPLIT - 1, rz)
    for face, out in ((IY0 - LIP_T - FIT, -1), (IY1 + LIP_T + FIT, 1)):
        prism_x(comp, body, CUT, snap_profile(face - out * 0.01, out, SNAP + 0.1 - FIT, 0.1),
                CX - SNAP_LEN / 2 - 1, CX + SNAP_LEN / 2 + 1)
    usb_openings(comp, body)
    vents(comp, body, Z_ROOF_IN - 0.1, Z_TOP + 0.1)
    arrow(comp, body, Z_TOP)
    # Clamp tubes onto the pads around the mounting holes; the pin tips sit in the bore.
    tube_bottom = PCB_T - PRELOAD
    for x, y in HOLES:
        cylinder(comp, body, JOIN, x, y, TUBE_D, tube_bottom, Z_ROOF_IN + 0.01)
        cylinder(comp, body, CUT, x, y, TUBE_BORE, tube_bottom - 0.01, PCB_T + PIN_ABOVE + 0.5)
    return body


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    root = design.rootComponent
    for occ in list(root.occurrences):
        if occ.component.name in ("Case base", "Case lid"):
            occ.deleteMe()
    results = {}
    for name, build in (("Case base", build_base), ("Case lid", build_lid)):
        occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
        occ.component.name = name
        body = build(occ.component)
        bb = body.boundingBox
        results[name] = [round(v * 10, 2) for v in (bb.minPoint.x, bb.minPoint.y, bb.minPoint.z,
                                                     bb.maxPoint.x, bb.maxPoint.y, bb.maxPoint.z)]
    print(results)
    print(f"outside {OX1 - OX0:.1f} x {OY1 - OY0:.1f} x {Z_TOP - Z_BOT:.1f} mm, split at z {Z_SPLIT:.2f}")
