import React from "react";
import { useCurrentFrame } from "remotion";
import { getSleeveInsertionPose } from "./dressing-motion.mjs";

const skin = "#C98F6C";
const shirt = "#D98252";
const ink = "#183D35";

export const SleeveInsertionIllustration: React.FC<{label:string}> = ({label}) => {
  const frame = useCurrentFrame();
  const pose = getSleeveInsertionPose(frame);
  const fingerOpacity = 1 - pose.occlusion;
  const cuffY = 324 - pose.fabricPull * 7 - pose.palmCompression * 2;
  const curl = pose.fingerCurl;
  const spread = pose.fingerSpread;
  return <svg viewBox="0 0 900 570" width="100%" height="100%" role="img" aria-label={`Ilustrasi ${label}: siku, pergelangan, genggaman, dan kain bergerak saat tangan masuk ke lengan baju`}>
    <defs>
      <linearGradient id="dressing-room" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stopColor="#FFF0DB"/><stop offset="100%" stopColor="#DCECE3"/></linearGradient>
      <linearGradient id="sleeve-shade" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#F3A477"/><stop offset="100%" stopColor="#A94F32"/></linearGradient>
      <clipPath id="sleeve-interior"><path d="M458 309 Q476 294 497 311 L510 342 Q482 357 458 339Z"/></clipPath>
    </defs>
    <rect x="18" y="18" width="864" height="534" rx="42" fill="url(#dressing-room)"/>
    <circle cx="770" cy="100" r="42" fill="#F2C27C" opacity=".85"/>
    <path d="M48 460 Q450 430 852 460 L852 520 L48 520Z" fill="#DDECE2"/>
    <path d="M320 400 L304 500 M420 400 L436 500" stroke="#36564B" strokeWidth="20" strokeLinecap="round"/>
    <path d="M340 310 Q365 286 405 302 L443 380 L322 390Z" fill="#A8C8D8" stroke="#66899A" strokeWidth="5"/>
    <circle cx="374" cy="252" r="46" fill={skin}/>
    <path d="M329 252 Q333 194 382 204 Q421 211 420 254 Q390 226 355 232Z" fill="#493B35"/>
    <circle cx="359" cy="253" r="4" fill={ink}/><circle cx="389" cy="253" r="4" fill={ink}/>
    <path d="M362 273 Q374 280 386 273" stroke="#7D4A3A" strokeWidth="3" fill="none" strokeLinecap="round"/>
    <path d={`M405 320 Q${pose.elbowX} ${pose.elbowY} ${pose.handX} ${pose.handY}`} stroke={skin} strokeWidth="23" fill="none" strokeLinecap="round"/>
    <circle cx={pose.elbowX} cy={pose.elbowY} r="12" fill={skin} stroke="#9B624C" strokeWidth="3"/>
    <path d={`M${pose.elbowX-7} ${pose.elbowY-2} Q${pose.elbowX} ${pose.elbowY-9-pose.elbowFlex*3} ${pose.elbowX+7} ${pose.elbowY-1}`} stroke="#9B624C" strokeWidth="2.5" fill="none" opacity=".7"/>
    <path d={`M${pose.elbowX+9} ${pose.elbowY+2} Q${pose.handX-20} ${pose.handY+8} ${pose.handX-5} ${pose.handY+2}`} stroke="#B8795D" strokeWidth="2" fill="none" opacity={fingerOpacity*.65}/>
    <path d="M610 255 L675 282 L704 324 L666 344 L642 312 L642 405 L526 405 L526 312 L502 344 L466 324 L494 282 L550 255 Q580 275 610 255Z" fill={shirt} stroke="#8C715D" strokeWidth="6" strokeLinejoin="round"/>
    <path d={`M496 316 Q510 ${306-pose.fabricPull*4-pose.fabricTwist*3} 530 316 L540 336 Q520 ${350+pose.fabricTwist*5} 500 337Z`} fill="url(#sleeve-shade)" opacity={0.35+pose.sleeveFold*.45}/>
    <path d={`M466 324 Q${pose.handX-18} 304 ${pose.handX} ${pose.handY}`} stroke={skin} strokeWidth="18" fill="none" strokeLinecap="round" opacity={1-pose.occlusion}/>
    <g transform={`translate(${pose.handX} ${pose.handY}) rotate(${pose.wristAngle}) scale(1 ${1-pose.palmCompression*.12})`} opacity={fingerOpacity}>
      <path d={`M-7 -10 Q-12 -20 ${-6+curl*5} -${28-curl*5} Q0 -33 5 -25 L10 -8 Q14 -16 19 -12 Q24 -8 19 2 L14 12 Q7 20 -7 15 Q-17 10 -15 0Z`} fill={skin} stroke="#9B624C" strokeWidth="3" strokeLinejoin="round"/>
      <path d={`M-8 -5 Q${-14-spread*.5} -${22-spread*.35} -${22-spread*.5} -${27-curl*8} Q-28 -28 -29 -20 L-22 0`} fill={skin} stroke="#9B624C" strokeWidth="2.5" strokeLinecap="round"/>
      <path d={`M-3 -17 Q-5 -${34-spread*.45} 1 -${39-curl*8} Q8 -42 8 -32 L7 -14`} fill={skin} stroke="#9B624C" strokeWidth="2.5" strokeLinecap="round"/>
      <path d={`M5 -16 Q8 -${34-spread*.3} 15 -${37-curl*9} Q22 -38 20 -28 L15 -11`} fill={skin} stroke="#9B624C" strokeWidth="2.5" strokeLinecap="round"/>
      <path d={`M12 -9 Q18 -${23-spread*.2} 24 -${24-curl*9} Q31 -24 27 -15 L19 1`} fill={skin} stroke="#9B624C" strokeWidth="2.5" strokeLinecap="round"/>
      <path d={`M-10 5 Q${-2+pose.thumbOpposition*7} ${12-pose.thumbOpposition*5} ${8+pose.thumbOpposition*4} 4 Q12 0 8 -5`} fill={skin} stroke="#9B624C" strokeWidth="3" strokeLinecap="round"/>
      <path d={`M-5 0 Q1 5 8 1`} stroke="#9B624C" strokeWidth="2" fill="none" opacity=".7"/>
    </g>
    <path d={`M466 310 Q484 ${294-pose.fabricPull*5-pose.fabricTwist*4} 503 309 L522 324 Q505 ${345+pose.sleeveStretch*3} 483 343 L466 337Z`} fill={shirt} stroke="#8C715D" strokeWidth="3" opacity={pose.occlusion*.96}/>
    <path d={`M466 ${cuffY-12} Q478 ${cuffY-24-pose.cuffCompression*4} 493 ${cuffY-10} L504 ${cuffY+13} Q485 ${cuffY+24} 466 ${cuffY+12}Z`} fill="#B85F3C" stroke="#8C715D" strokeWidth="5"/>
    <path d={`M470 ${cuffY-7} Q481 ${cuffY-16-pose.cuffCompression*2} 493 ${cuffY-6}`} stroke="#F6C6A8" strokeWidth="3" fill="none"/>
    <path d={`M476 300 Q490 ${291-pose.sleeveFold*5-pose.fabricTwist*3} 506 305 M482 345 Q494 ${357+pose.sleeveFold*4+pose.fabricTwist*3} 511 346`} stroke="#8C715D" strokeWidth="3" fill="none" opacity={pose.sleeveFold}/>
    <path d={`M480 316 Q490 ${308-pose.sleeveStretch*7} 500 316 M482 338 Q494 ${347+pose.fabricTwist*5} 507 338`} stroke="#F6C6A8" strokeWidth="2.5" fill="none" opacity={pose.sleeveStretch*.75}/>
    <path d={`M502 324 Q${pose.handX-4} 302 558 296`} stroke="#B85F3C" strokeWidth="3" fill="none" opacity=".3"/>
    <path d="M545 255 Q580 274 615 255" stroke="#FFF1DE" strokeWidth="7" fill="none"/>
    <path d="M690 410 Q730 355 770 410" stroke={shirt} strokeWidth="8" fill="none" strokeLinecap="round"/>
    <circle cx="730" cy="330" r="22" fill={skin}/><path d="M710 325 Q710 292 734 296 Q758 300 751 326" fill="#493B35"/>
    <text x="450" y="492" textAnchor="middle" fontSize="20" fill="#183D35" fontWeight="700">
      {pose.phase === "approach" ? "SIKU DAN PERGELANGAN MENDEKAT" : pose.phase === "contact" ? "TELAPAK MENYENTUH KAIN" : pose.phase === "insert" ? "JARI MENEKUK, KAIN MEREGANG" : "GENGGAMAN RILEKS DI DALAM LENGAN"}
    </text>
  </svg>;
};
