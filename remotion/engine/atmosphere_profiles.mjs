export const ATMOSPHERE_PRESETS = Object.freeze(["neutral","warm","calm","playful","focused","supportive"]);
const clamp=(n,min,max)=>Math.min(max,Math.max(min,n));
const PALETTES={
 neutral:["rgba(255,255,255,0.12)","rgba(218,231,225,0.08)"],
 warm:["rgba(255,196,135,0.26)","rgba(244,220,174,0.13)"],
 calm:["rgba(147,190,202,0.22)","rgba(198,222,220,0.12)"],
 playful:["rgba(255,205,125,0.22)","rgba(185,213,239,0.16)"],
 focused:["rgba(176,195,186,0.16)","rgba(229,224,205,0.1)"],
 supportive:["rgba(166,204,177,0.2)","rgba(242,210,188,0.12)"]
};
export function getAtmosphereFrame(preset="neutral",frame=0,intensity=0.5){
 const key=ATMOSPHERE_PRESETS.includes(preset)?preset:"neutral";
 const strength=Number.isFinite(intensity)?clamp(intensity,0,1):0.5;
 const safeFrame=Number.isFinite(frame)?Math.max(0,frame):0;
 const pulse=0.5+0.5*Math.sin((safeFrame/90)*Math.PI*2);
 const opacity=Number((strength*(0.72+0.12*pulse)).toFixed(4));
 const [primary,secondary]=PALETTES[key];
 return {
  opacity,
  backgroundImage:`radial-gradient(ellipse at 18% 18%, ${primary} 0%, transparent 58%), radial-gradient(ellipse at 84% 76%, ${secondary} 0%, transparent 62%)`,
  backgroundColor:"transparent"
 };
}
