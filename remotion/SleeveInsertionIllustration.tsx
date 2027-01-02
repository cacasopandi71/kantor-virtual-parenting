import React from "react";
import { useCurrentFrame } from "remotion";
import { getSleeveInsertionPose } from "./dressing-motion.mjs";

const skin = "#C98F6C";
const shirt = "#D98252";
const ink = "#183D35";

export const SleeveInsertionIllustration: React.FC<{label:string}> = ({label}) => {
  const frame = useCurrentFrame();
  const pose = getSleeveInsertionPose(frame);
  return <svg viewBox="0 0 900 570" width="100%" height="100%" role="img" aria-label={`Ilustrasi ${label}: tangan masuk ke lengan baju`}>
    <defs><linearGradient id="dressing-room" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stopColor="#FFF0DB"/><stop offset="100%" stopColor="#DCECE3"/></linearGradient></defs>
    <rect x="18" y="18" width="864" height="534" rx="42" fill="url(#dressing-room)"/>
    <circle cx="770" cy="100" r="42" fill="#F2C27C" opacity=".85"/>
    <path d="M48 460 Q450 430 852 460 L852 520 L48 520Z" fill="#DDECE2"/>
    <path d="M320 400 L304 500 M420 400 L436 500" stroke="#36564B" strokeWidth="20" strokeLinecap="round"/>
    <path d="M340 310 Q365 286 405 302 L443 380 L322 390Z" fill="#A8C8D8" stroke="#66899A" strokeWidth="5"/>
    <circle cx="374" cy="252" r="46" fill={skin}/>
    <path d="M329 252 Q333 194 382 204 Q421 211 420 254 Q390 226 355 232Z" fill="#493B35"/>
    <circle cx="359" cy="253" r="4" fill={ink}/><circle cx="389" cy="253" r="4" fill={ink}/>
    <path d="M362 273 Q374 280 386 273" stroke="#7D4A3A" strokeWidth="3" fill="none" strokeLinecap="round"/>
    <path d={`M405 320 Q${pose.elbowX} ${pose.elbowY} ${pose.handX} ${pose.handY}`} stroke={skin} strokeWidth="24" fill="none" strokeLinecap="round"/>
    <path d="M610 255 L675 282 L704 324 L666 344 L642 312 L642 405 L526 405 L526 312 L502 344 L466 324 L494 282 L550 255 Q580 275 610 255Z" fill={shirt} stroke="#8C715D" strokeWidth="6" strokeLinejoin="round"/>
    <path d={`M502 324 Q${pose.handX - 4} 302 558 296`} stroke="#B85F3C" strokeWidth="4" fill="none" opacity=".45"/>
    <path d={`M466 324 L502 324 Q${pose.handX - 8} 302 ${pose.handX} ${pose.handY}`} stroke={skin} strokeWidth="19" fill="none" strokeLinecap="round" opacity={1 - pose.occlusion * .58}/>
    <circle cx={pose.handX} cy={pose.handY} r={12 - pose.occlusion * 4} fill={skin} stroke="#9B624C" strokeWidth="3"/>
    <path d="M500 316 Q510 303 521 316 L521 333 Q510 343 500 333Z" fill={shirt} stroke="#8C715D" strokeWidth="4"/>
    <path d="M521 316 Q530 307 539 316" stroke="#F6C6A8" strokeWidth="3" fill="none" opacity=".8"/>
    <path d="M545 255 Q580 274 615 255" stroke="#FFF1DE" strokeWidth="7" fill="none"/>
    <path d="M690 410 Q730 355 770 410" stroke="#D98252" strokeWidth="8" fill="none" strokeLinecap="round"/>
    <circle cx="730" cy="330" r="22" fill={skin}/><path d="M710 325 Q710 292 734 296 Q758 300 751 326" fill="#493B35"/>
    <text x="450" y="492" textAnchor="middle" fontSize="20" fill="#183D35" fontWeight="700">
      {pose.phase === "approach" ? "MENDEKATI LUBANG LENGAN" : pose.phase === "contact" ? "KONTAK DENGAN KAIN" : pose.phase === "insert" ? "TANGAN MASUK KE LENGAN" : "TANGAN BERADA DI DALAM LENGAN"}
    </text>
  </svg>;
};
