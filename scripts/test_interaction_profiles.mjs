import test from "node:test";
import assert from "node:assert/strict";
import {getInteractionFrame,resolveInteractionTarget} from "../remotion/engine/interaction_profiles.mjs";
const chars=[{id:"child",x:20,y:50},{id:"parent",x:80,y:50}],props=[{id:"shirt",x:55,y:42}];
test("resolves prop and character targets without changing coordinates",()=>{assert.deepEqual(resolveInteractionTarget({actorId:"child",targetType:"prop",targetId:"shirt"},chars,props),{actor:{x:20,y:50},target:{x:55,y:42}});assert.equal(resolveInteractionTarget({actorId:"child",targetType:"character",targetId:"parent"},chars,props).target.x,80);});
test("returns deterministic bounded interaction frame data",()=>{const a=getInteractionFrame("reach",24,0.7),b=getInteractionFrame("reach",24,0.7);assert.deepEqual(a,b);assert.equal(a.progress,0.7);assert.ok(a.opacity>=0&&a.opacity<=1);assert.equal(getInteractionFrame("unknown",0),null);});
test("safely handles missing actor or target",()=>{assert.equal(resolveInteractionTarget({actorId:"missing",targetType:"prop",targetId:"shirt"},chars,props),null);assert.equal(resolveInteractionTarget({actorId:"child",targetType:"prop",targetId:"missing"},chars,props),null);});
