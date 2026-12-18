"""Controller-owned asset definitions. Model output cannot choose arbitrary scripts."""
import core

CHAIR = (dict(core.BOUNDS), dict(core.DEFAULT), dict(core.TARGET))
GADA_BOUNDS = {
    'head_radius': (0.65, 1.35), 'head_height': (1.25, 2.25),
    'shaft_length': (2.1, 3.3), 'shaft_radius': (0.10, 0.23),
    'neck_height': (0.4, 0.9), 'pommel_radius': (0.25, 0.5),
    'rib_thickness': (0.018, 0.065), 'ornament_scale': (0.65, 1.4),
    'gold_roughness': (0.16, 0.6), 'steel_roughness': (0.3, 0.8),
    'gem_size': (0.045, 0.13), 'ring_thickness': (0.018, 0.065),
}
GADA_DEFAULT = dict(head_radius=0.94, head_height=1.65, shaft_length=2.65,
    shaft_radius=0.145, neck_height=0.62, pommel_radius=0.36,
    rib_thickness=0.032, ornament_scale=0.9, gold_roughness=0.32,
    steel_roughness=0.5, gem_size=0.075, ring_thickness=0.035)

def configure(asset):
    if asset == 'chair':
        bounds, defaults, targets = CHAIR
    elif asset == 'gada':
        bounds, defaults, targets = GADA_BOUNDS, GADA_DEFAULT, GADA_DEFAULT
    else:
        raise ValueError('Supported assets: chair, gada')
    for destination, source in ((core.BOUNDS,bounds),(core.DEFAULT,defaults),(core.TARGET,targets)):
        destination.clear()
        destination.update(source)
