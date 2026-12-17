"""Stage 5: BP_DS_BoardSpot, the one way a board comes to lie in the world without anyone calling it. Placed in a map (own maps; Dead Ollie
spawns two by a soft class path, see its plan) or spawned by AltUI's button "Put a board down" (BP_DS_Caller.Drop Board): at BeginPlay it
looks for the ground under itself (a line from SPOT_UP above to SPOT_TRACE below), spawns a lying BP_DS_Board there with its own yaw
(the arrow is the nose) and keeps it in Board, then lives SPOT_LIFE s more (the caller reads Board right after spawning it). Boards are
not saved: after a load only the spots of the level make new ones. The arrow shows only in the editor."""
from bpdsl import G, blueprint, component, var, K_SYS, E_ACTOR
from ds_expr import X, E, num
from deadsk8 import names, carry as C, settings as ST


def event_graph():
    g = G(); x = X(g, "eg")
    g.event("bp", E_ACTOR, "ReceiveBeginPlay")
    at = lambda: x.loc()
    tr, ok, hr = x.trace(x.up(at(), C.SPOT_UP), x.up(at(), -C.SPOT_TRACE)); hb = x.hit(hr)
    b = x.br(ok)
    yaw = x.yaw_of(x.call(E_ACTOR, "K2_GetActorRotation", self=x.me()))
    tf = x.m("MakeTransform", Location=x.up("@%s.ImpactPoint" % hb, ST.SPAWN_LIFT), Rotation=x.rot(yaw), Scale="1.0,1.0,1.0")
    sp = x.nid("sp"); g.n(sp, "spawn", **{"class": names.BOARD_CLASS, "in": {"SpawnTransform": tf, "CollisionHandlingOverride": "AlwaysSpawn"}})
    life = x.do(E_ACTOR, "SetLifeSpan", self=x.me(), InLifespan=num(C.SPOT_LIFE))
    g.chain("bp", tr, b); g.chain(b + ":then", sp, x.setv("Board", "@%s.ReturnValue" % sp), life); g.chain(b + ":else", life)
    return g


def spot_bp():
    comps = [component("Root", E + "SceneComponent", Mobility="Movable"),
             component("Arrow", E + "ArrowComponent", "Root", Mobility="Movable", bHiddenInGame=True, ArrowSize="1.5")]
    return blueprint(names.SPOT, E_ACTOR, event_graph=event_graph(), components=comps, defaults={"bCanBeDamaged": False},
                     variables=[var("Board", "object:" + names.BOARD_CLASS)])
