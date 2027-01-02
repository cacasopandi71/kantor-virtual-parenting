import { readFile } from "node:fs/promises";
import path from "node:path";
const enums={layout:["center-stage","split-stage","focus-card"],animation:["gentle-enter","float","emphasis","still"],transition:["cut","fade","slide-left","slide-right","zoom"],camera:["static","push-in","pull-out","pan-left","pan-right"],role:["child","parent","teacher"],pose:["neutral","reach","observe","help","celebrate","sit"],action:["choose-clothes","practice-dressing","observe-child","offer-help","celebrate","talk"]};
const color=/^#[0-9a-f]{6}$/i;
export function validateStoryboard(data){
 const errors=[]; if(!data||typeof data!=="object"||Array.isArray(data))return ["storyboard must be an object"];
 if(data.version!==1)errors.push("version must equal 1");
 if(typeof data.title!=="string"||!data.title.trim()||data.title.length>160)errors.push("title must be non-empty and at most 160 characters");
 if(!["shorts","longform"].includes(data.format))errors.push("format must be shorts or longform");
 if(data.fps!==30)errors.push("fps must equal 30");
 if(data.background!==undefined&&!color.test(data.background))errors.push("background must be a hex color");
 if(!Array.isArray(data.scenes)||data.scenes.length<1||data.scenes.length>60)return [...errors,"scenes must contain 1 to 60 entries"];
 const ids=new Set();
 data.scenes.forEach((s,i)=>{const p=`scenes[${i}]`;if(!s||typeof s!=="object"||Array.isArray(s)){errors.push(`${p} must be an object`);return;}
 if(typeof s.id!=="string"||!/^[a-z0-9][a-z0-9-]{1,47}$/.test(s.id))errors.push(`${p}.id is invalid`);else if(ids.has(s.id))errors.push(`${p}.id must be unique`);else ids.add(s.id);
 if(!Number.isInteger(s.durationFrames)||s.durationFrames<45||s.durationFrames>1800)errors.push(`${p}.durationFrames must be an integer from 45 to 1800`);
 for(const key of ["layout","animation"])if(!enums[key].includes(s[key]))errors.push(`${p}.${key} is unsupported`);
 if(s.transition!==undefined){if(!s.transition||typeof s.transition!=="object"||Array.isArray(s.transition)||!enums.transition.includes(s.transition.type))errors.push(`${p}.transition.type is unsupported`);if(!Number.isInteger(s.transition?.durationFrames)||s.transition.durationFrames<1||s.transition.durationFrames>30)errors.push(`${p}.transition.durationFrames must be an integer from 1 to 30`);if(Number.isInteger(s.durationFrames)&&Number.isInteger(s.transition?.durationFrames)&&s.transition.durationFrames>=s.durationFrames)errors.push(`${p}.transition.durationFrames must be shorter than the scene`);if(s.transition&&Object.keys(s.transition).some(k=>!["type","durationFrames"].includes(k)))errors.push(`${p}.transition contains unsupported properties`);}
 if(s.camera!==undefined){if(!s.camera||typeof s.camera!=="object"||Array.isArray(s.camera)||!enums.camera.includes(s.camera.type))errors.push(`${p}.camera.type is unsupported`);if(s.camera?.intensity!==undefined&&(!Number.isFinite(s.camera.intensity)||s.camera.intensity<0||s.camera.intensity>1))errors.push(`${p}.camera.intensity must be between 0 and 1`);if(s.camera&&Object.keys(s.camera).some(k=>!["type","intensity"].includes(k)))errors.push(`${p}.camera contains unsupported properties`);}
 if(!Array.isArray(s.characters)||s.characters.length<1||s.characters.length>4)errors.push(`${p}.characters must contain 1 to 4 characters`);else s.characters.forEach((c,j)=>{const q=`${p}.characters[${j}]`;if(!c||typeof c!=="object"){errors.push(`${q} must be an object`);return;}if(typeof c.id!=="string"||!c.id.trim())errors.push(`${q}.id is required`);for(const key of ["role","pose"])if(!enums[key].includes(c[key]))errors.push(`${q}.${key} is unsupported`);if(![c.x,c.y].every(v=>Number.isFinite(v)&&v>=0&&v<=100))errors.push(`${q}.x and y must be between 0 and 100`);if(!Number.isFinite(c.scale)||c.scale<0.35||c.scale>1.8)errors.push(`${q}.scale must be between 0.35 and 1.8`);if(!color.test(c.color??""))errors.push(`${q}.color must be a hex color`);});
 if(!s.action||!enums.action.includes(s.action.kind)||typeof s.action.label!=="string"||!s.action.label.trim()||s.action.label.length>100)errors.push(`${p}.action is invalid`);
 if(typeof s.caption!=="string"||!s.caption.trim()||s.caption.length>300)errors.push(`${p}.caption is invalid`);
 if(s.accent!==undefined&&!color.test(s.accent))errors.push(`${p}.accent must be a hex color`);
 });return errors;
}
if(process.argv[1]&&import.meta.url===new URL(`file://${path.resolve(process.argv[1])}`).href){const file=process.argv[2];if(!file){console.error("Usage: node scripts/validate_storyboard.mjs <storyboard.json>");process.exit(2);}try{const data=JSON.parse(await readFile(file,"utf8"));const errors=validateStoryboard(data);if(errors.length){errors.forEach(e=>console.error(e));process.exit(1);}console.log(`Valid storyboard: ${data.scenes.length} scenes, ${data.format}, ${data.scenes.reduce((n,s)=>n+s.durationFrames,0)} frames`);}catch(e){console.error(e.message);process.exit(1);}}
