const kinds=["reach","hold","point","assist","place"];
export function getInteractionFrame(kind,frame,progress=1){
 if(!kinds.includes(kind))return null;
 const safe=Math.max(0,Math.min(1,Number.isFinite(progress)?progress:1)),pulse=(Math.sin(frame/8)+1)/2;
 return {progress:safe,pulse,opacity:0.18+safe*0.42+pulse*0.12,dashOffset:-(frame%24),arm:kind==="assist"||kind==="place"?"help":kind==="hold"?"hold":kind==="point"?"point":"reach"};
}
export function resolveInteractionTarget(interaction,characters,props){
 if(!interaction||!Array.isArray(characters)||!Array.isArray(props))return null;
 const actor=characters.find(item=>item.id===interaction.actorId);
 const target=(interaction.targetType==="prop"?props:characters).find(item=>item.id===interaction.targetId);
 if(!actor||!target)return null;
 return {actor:{x:actor.x,y:actor.y},target:{x:target.x,y:target.y}};
}
