import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { Reflector } from 'three/examples/jsm/objects/Reflector.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { SMAAPass } from 'three/examples/jsm/postprocessing/SMAAPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';

const $=(id:string)=>document.getElementById(id)!;
const params=new URLSearchParams(location.search);
const canvas=$('game') as HTMLCanvasElement;
const renderer=new THREE.WebGLRenderer({canvas,antialias:false,powerPreference:'high-performance'});
renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.12;
renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;
renderer.outputColorSpace=THREE.SRGBColorSpace;
const scene=new THREE.Scene();scene.fog=new THREE.FogExp2(0xf2b183,0.00003);
const camera=new THREE.PerspectiveCamera(62,innerWidth/innerHeight,0.1,30000);
let W=innerWidth,H=innerHeight,pixelRatio=Math.min(devicePixelRatio,1.6);
const composer=new EffectComposer(renderer);
composer.addPass(new RenderPass(scene,camera));
const bloom=new UnrealBloomPass(new THREE.Vector2(W,H),0.42,0.75,0.82);composer.addPass(bloom);
composer.addPass(new SMAAPass());composer.addPass(new OutputPass());
function resize(){W=innerWidth;H=innerHeight;camera.aspect=W/H;camera.updateProjectionMatrix();renderer.setPixelRatio(pixelRatio);renderer.setSize(W,H);composer.setSize(W,H);}
addEventListener('resize',resize);resize();

// ---------- sky / lights ----------
const skyUni={top:{value:new THREE.Color(0x2c5f9e)},mid:{value:new THREE.Color(0xf7b267)},bot:{value:new THREE.Color(0x3b4a63)},sunDir:{value:new THREE.Vector3(-0.55,0.18,-0.8).normalize()},sunCol:{value:new THREE.Color(0xffc37a)}};
const sky=new THREE.Mesh(new THREE.SphereGeometry(14000,32,18),new THREE.ShaderMaterial({side:THREE.BackSide,depthWrite:false,fog:false,uniforms:skyUni,
vertexShader:`varying vec3 v;void main(){v=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
fragmentShader:`varying vec3 v;uniform vec3 top,mid,bot,sunDir,sunCol;void main(){float h=v.y;vec3 c=h>0.12?mix(mid,top,smoothstep(0.12,0.65,h)):mix(bot,mid,smoothstep(-0.25,0.12,h));float s=max(dot(v,sunDir),0.);c+=sunCol*(pow(s,700.)*3.2+pow(s,24.)*0.55+pow(s,4.)*0.18);gl_FragColor=vec4(c,1.);}`}));
scene.add(sky);
const sun=new THREE.DirectionalLight(0xffd9a8,3.2);sun.position.set(-3500,1400,-5200);sun.castShadow=true;
sun.shadow.mapSize.set(2048,2048);sun.shadow.camera.left=-900;sun.shadow.camera.right=900;sun.shadow.camera.top=900;sun.shadow.camera.bottom=-900;sun.shadow.camera.far=14000;sun.shadow.bias=-0.0004;
scene.add(sun);scene.add(sun.target);
scene.add(new THREE.HemisphereLight(0xbdd9ff,0x5a4a38,0.85));
function setTOD(mode:string){
  if(mode==='day'){skyUni.top.value.set(0x2f7fd6);skyUni.mid.value.set(0xbfe0f5);skyUni.bot.value.set(0x6d8aa5);skyUni.sunDir.value.set(-0.4,0.72,-0.55).normalize();skyUni.sunCol.value.set(0xfff2d8);sun.color.set(0xfff1da);sun.intensity=3.4;sun.position.set(-2600,4800,-3600);(scene.fog as THREE.FogExp2).color.set(0xc4dcee);(scene.fog as THREE.FogExp2).density=0.000026;ocean.material.color.set(0x0a6aa8);renderer.toneMappingExposure=1.05;}
  else{skyUni.top.value.set(0x2c5f9e);skyUni.mid.value.set(0xf7b267);skyUni.bot.value.set(0x3b4a63);skyUni.sunDir.value.set(-0.55,0.18,-0.8).normalize();skyUni.sunCol.value.set(0xffc37a);sun.color.set(0xffd9a8);sun.intensity=3.2;sun.position.set(-3500,1400,-5200);(scene.fog as THREE.FogExp2).color.set(0xf2b183);(scene.fog as THREE.FogExp2).density=0.00003;ocean.material.color.set(0x0d4f86);renderer.toneMappingExposure=1.12;}
}

// ---------- terrain / ocean / city ----------
// value-noise fbm + ridged multifractal with domain warp (v3: no cone mountains)
function hash2(x:number,z:number){const s=Math.sin(x*127.1+z*311.7)*43758.5453;return s-Math.floor(s);}
function vnoise(x:number,z:number){const xi=Math.floor(x),zi=Math.floor(z),xf=x-xi,zf=z-zi,u=xf*xf*(3-2*xf),v=zf*zf*(3-2*zf);
  return hash2(xi,zi)*(1-u)*(1-v)+hash2(xi+1,zi)*u*(1-v)+hash2(xi,zi+1)*(1-u)*v+hash2(xi+1,zi+1)*u*v;}
function fbm(x:number,z:number,oct=5){let a=0.5,f=1,s=0,n=0;for(let i=0;i<oct;i++){s+=a*vnoise(x*f,z*f);n+=a;a*=0.5;f*=2.03;}return s/n;}
function ridged(x:number,z:number,oct=5){let a=0.55,f=1,s=0,n=0,w=1;for(let i=0;i<oct;i++){let v=1-Math.abs(vnoise(x*f,z*f)*2-1);v=v*v*w;s+=a*v;n+=a;w=Math.min(1,v*2.2);a*=0.5;f*=2.11;}return s/n;}
function noise(x:number,z:number){return fbm(x*0.0016+7.3,z*0.0016-2.1)*2-1;}
function terrainH(x:number,z:number){
  const coast=THREE.MathUtils.smoothstep(x,-2600,1800);
  const wx=x+900*(fbm(x*0.00035+3.1,z*0.00035)-0.5)*2, wz=z+900*(fbm(x*0.00035,z*0.00035+8.7)-0.5)*2;
  let h=coast*(120+fbm(wx*0.0011,wz*0.0011)*340);
  const mMask=THREE.MathUtils.smoothstep(fbm(wx*0.00028+11,wz*0.00028-4),0.48,0.78);
  h+=coast*mMask*Math.pow(ridged(wx*0.00085,wz*0.00085),1.6)*2100;
  h+=coast*ridged(wx*0.004,wz*0.004,4)*90;
  // canyon landmark carved east
  const cd=Math.abs(z-2600-500*Math.sin(x*0.0006));
  h-=coast*THREE.MathUtils.smoothstep(cd,900,180)*420*THREE.MathUtils.smoothstep(x,1800,3600);
  const cityD=Math.hypot(x-1500,z+600);h*=THREE.MathUtils.clamp(cityD/1500,0.1,1);
  const baseD=Math.hypot(x+800,z-3200);h*=THREE.MathUtils.clamp(baseD/900,0.25,1);
  return h-30;
}
{
  const seg=300,size=15000,geo=new THREE.PlaneGeometry(size,size,seg,seg);geo.rotateX(-Math.PI/2);
  const pos=geo.attributes.position,cols:number[]=[];
  for(let i=0;i<pos.count;i++)pos.setY(i,terrainH(pos.getX(i),pos.getZ(i)));
  geo.computeVertexNormals();
  const nrm=geo.attributes.normal,ss=THREE.MathUtils.smoothstep,cl=(v:number)=>THREE.MathUtils.clamp(v,0,1);
  const cWet=new THREE.Color(0x6b5f45),cSand=new THREE.Color(0xb9a273),cGrassD=new THREE.Color(0x2f4a22),cGrassL=new THREE.Color(0x4f6b2e),
    cDry=new THREE.Color(0x77703f),cForest=new THREE.Color(0x1f3519),cRockD=new THREE.Color(0x3f3934),cRockL=new THREE.Color(0x6a6058),cSnow=new THREE.Color(0xe6edf2),
    c=new THREE.Color(),rk=new THREE.Color();
  for(let i=0;i<pos.count;i++){const x=pos.getX(i),z=pos.getZ(i),h=pos.getY(i),ny=nrm.getY(i),slope=1-ny;
    const n1=noise(x*2.3+400,z*2.3),n2=noise(x*5.1,z*5.1-700),n3=noise(x*9.7+130,z*9.7);
    c.copy(cGrassD).lerp(cGrassL,cl(0.5+n1*0.6));
    c.lerp(cDry,cl(n2*0.9)*0.6*ss(h,60,420));
    c.lerp(cForest,ss(n3,0.15,0.45)*(1-ss(h,500,800))*0.7);
    rk.copy(cRockD).lerp(cRockL,cl(0.5+n2*0.5));
    c.lerp(rk,cl(ss(slope,0.1,0.34)+ss(h,380,820)));
    c.lerp(cSnow,ss(h+n1*120,820,1150)*(1-ss(slope,0.3,0.55)));
    c.lerp(cSand,1-ss(h,4,22));c.lerp(cWet,1-ss(h,-12,4));
    c.multiplyScalar(0.74+0.26*ny); // cheap cavity darkening on steep faces
    cols.push(c.r,c.g,c.b);}
  geo.setAttribute('color',new THREE.Float32BufferAttribute(cols,3));
  const terr=new THREE.Mesh(geo,new THREE.MeshStandardMaterial({vertexColors:true,roughness:0.95,metalness:0}));
  terr.receiveShadow=true;scene.add(terr);
}
const reflector=new Reflector(new THREE.CircleGeometry(9500,48),{clipBias:0.003,textureWidth:1024,textureHeight:1024,color:0x5d8fb8});
reflector.rotation.x=-Math.PI/2;reflector.position.y=-4;scene.add(reflector);
// Tileable wave normal map (integer wave numbers) — many tiny facets catch the sun as glints, bloom picks them up.
function waveNormalTex(){const N=256,cv=document.createElement('canvas');cv.width=cv.height=N;const g=cv.getContext('2d')!,img=g.createImageData(N,N);
  const waves:[number,number,number,number][]=[[3,1,0.9,0.3],[-2,5,0.6,1.7],[7,-4,0.35,2.4],[11,9,0.2,4.1],[-13,6,0.15,0.9],[17,-15,0.1,5.3],[23,4,0.06,2.2]];
  for(let y=0;y<N;y++)for(let x=0;x<N;x++){let dx=0,dy=0;
    for(const [kx,ky,a,ph] of waves){const c=Math.cos(2*Math.PI*(kx*x+ky*y)/N+ph)*a*2*Math.PI/N;dx+=c*kx;dy+=c*ky;}
    const nx=-dx*2.5,nyy=-dy*2.5,l=Math.hypot(nx,nyy,1),o=(y*N+x)*4;
    img.data[o]=(nx/l*0.5+0.5)*255;img.data[o+1]=(nyy/l*0.5+0.5)*255;img.data[o+2]=(1/l*0.5+0.5)*255;img.data[o+3]=255;}
  g.putImageData(img,0,0);const t=new THREE.CanvasTexture(cv);t.wrapS=t.wrapT=THREE.RepeatWrapping;t.repeat.set(420,420);
  t.anisotropy=renderer.capabilities.getMaxAnisotropy();return t;}
const ocean=new THREE.Mesh(new THREE.CircleGeometry(9500,48),new THREE.MeshStandardMaterial({color:0x0d4f86,roughness:0.06,metalness:0,transparent:true,opacity:0.78,normalMap:waveNormalTex(),normalScale:new THREE.Vector2(0.55,0.55)}));
ocean.rotation.x=-Math.PI/2;ocean.position.y=-2;scene.add(ocean);
function windowTex(){const cv=document.createElement('canvas');cv.width=64;cv.height=128;const g=cv.getContext('2d')!;g.fillStyle='#7d8894';g.fillRect(0,0,64,128);
for(let y=6;y<122;y+=10)for(let x=5;x<58;x+=10){g.fillStyle=Math.random()<0.55?'#ffd98a':'#2c3e50';g.fillRect(x,y,6,6);}
const t=new THREE.CanvasTexture(cv);t.colorSpace=THREE.SRGBColorSpace;return t;}
{
  const geo=new THREE.BoxGeometry(1,1,1);geo.translate(0,0.5,0);
  const wt=windowTex();
  const mat=new THREE.MeshStandardMaterial({map:wt,roughness:0.7,metalness:0.15,emissive:0xffca7a,emissiveIntensity:0.22,emissiveMap:wt});
  const city=new THREE.InstancedMesh(geo,mat,1100);const m=new THREE.Matrix4(),q=new THREE.Quaternion(),e=new THREE.Euler(),v=new THREE.Vector3(),s=new THREE.Vector3();
  let placed=0,guard=0;
  while(placed<1100&&guard++<20000){const gx=Math.floor(Math.random()*26)-13,gz=Math.floor(Math.random()*26)-13;const x=1500+gx*104+(Math.random()-0.5)*36,z=-600+gz*104+(Math.random()-0.5)*36,h=terrainH(x,z);if(h<-5)continue;
    const dc=Math.hypot(x-1500,z+600);const bh=(26+Math.pow(Math.random(),2.2)*300)*THREE.MathUtils.clamp(1.25-dc/1900,0.25,1.25);e.set(0,(Math.random()<0.85?0:Math.PI/4),0);q.setFromEuler(e);
    v.set(x,h-2,z);s.set(34+Math.random()*46,bh,34+Math.random()*46);m.compose(v,q,s);city.setMatrixAt(placed++,m);}
  city.count=placed;city.castShadow=true;city.receiveShadow=true;scene.add(city);
  const pineGeo=mergeGeometries([new THREE.CylinderGeometry(0.7,1.1,9,5).translate(0,-12,0),new THREE.ConeGeometry(10,22,8).translate(0,-2,0),new THREE.ConeGeometry(7.5,19,8).translate(0,7,0),new THREE.ConeGeometry(4.5,15,7).translate(0,15,0)])!;
  const pine=new THREE.InstancedMesh(pineGeo,new THREE.MeshStandardMaterial({color:0x2a5230,roughness:0.95,flatShading:true}),3200);
  placed=0;guard=0;
  while(placed<3200&&guard++<40000){const x=(Math.random()-0.5)*11000,z=(Math.random()-0.5)*11000,h=terrainH(x,z);if(h<15||h>620)continue;
    e.set(0,Math.random()*3,0);q.setFromEuler(e);const sc=0.7+Math.random()*1.3;v.set(x,h+14*sc,z);s.set(sc,sc,sc);m.compose(v,q,s);pine.setMatrixAt(placed++,m);}
  pine.count=placed;scene.add(pine);
}
// Landmark: cable-stayed bridge over bay + skyline tower + harbor cranes (visible after turns)
{
  const conc=new THREE.MeshStandardMaterial({color:0x9aa3ab,roughness:0.8});
  const deck=new THREE.Mesh(new THREE.BoxGeometry(3400,18,90),conc);deck.position.set(-900,120,900);deck.rotation.y=0.5;scene.add(deck);
  for(const t of[-0.28,0.28]){const px=-900+Math.cos(-0.5)*3400*t,pz=900+Math.sin(0.5)*3400*t;
    const py=new THREE.Mesh(new THREE.BoxGeometry(36,520,36),conc);py.position.set(px,260,pz);scene.add(py);
    const cableMat=new THREE.LineBasicMaterial({color:0xdfe8ee,transparent:true,opacity:0.8});
    for(let i=-6;i<=6;i++){if(!i)continue;const ax=px+Math.cos(-0.5)*i*210,az=pz+Math.sin(0.5)*i*210;
      const g=new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(px,510,pz),new THREE.Vector3(ax,128,az)]);
      scene.add(new THREE.Line(g,cableMat));}}
  const tower=new THREE.Mesh(new THREE.CylinderGeometry(28,60,620,10),new THREE.MeshStandardMaterial({color:0xb8c4cc,roughness:0.4,metalness:0.3}));
  tower.position.set(1500,terrainH(1500,-600)+310,-600);scene.add(tower);
  const pod=new THREE.Mesh(new THREE.CylinderGeometry(85,85,42,14),new THREE.MeshStandardMaterial({color:0x8fa5b2,roughness:0.35,metalness:0.4}));
  pod.position.set(1500,terrainH(1500,-600)+560,-600);scene.add(pod);
  const craneMat=new THREE.MeshStandardMaterial({color:0xc75b39,roughness:0.7});
  for(let i=0;i<6;i++){const x=200+i*260,z=1450+((i%2)*160);
    const leg=new THREE.Mesh(new THREE.BoxGeometry(18,150,18),craneMat);leg.position.set(x,75,z);scene.add(leg);
    const boom=new THREE.Mesh(new THREE.BoxGeometry(230,14,14),craneMat);boom.position.set(x-70,150,z);scene.add(boom);}
}
// Soft layered clouds: flattened ellipsoids whose alpha fades to zero at the silhouette (view·normal),
// sun-side lit, dark undersides, forward scatter toward the sun, fogged like the scene. Shares sky/fog uniforms so TOD stays in sync.
const cloudUni={sunDir:{value:skyUni.sunDir.value},sunCol:{value:skyUni.sunCol.value},fogCol:{value:(scene.fog as THREE.FogExp2).color},fogD:{value:0.00003},opacity:{value:0.5}};
const cloudMat=new THREE.ShaderMaterial({uniforms:cloudUni,transparent:true,depthWrite:false,
vertexShader:`varying vec3 vN,vV;varying float vY;void main(){mat4 mw=modelMatrix*instanceMatrix;mat3 m3=mat3(mw);
  vec3 sc=vec3(dot(m3[0],m3[0]),dot(m3[1],m3[1]),dot(m3[2],m3[2]));vN=normalize(m3*(normal/sc)); // inverse-transpose for R*S
  vec4 wp=mw*vec4(position,1.);vV=cameraPosition-wp.xyz;vY=position.y;gl_Position=projectionMatrix*viewMatrix*wp;}`,
fragmentShader:`uniform vec3 sunDir,sunCol,fogCol;uniform float fogD,opacity;varying vec3 vN,vV;varying float vY;
void main(){vec3 n=normalize(vN),v=normalize(vV);float d=length(vV);
  float rim=abs(dot(n,v));float a=pow(rim,2.4)*opacity*smoothstep(40.,300.,d);
  float lit=clamp(dot(n,sunDir)*0.5+0.5,0.,1.);
  float scat=pow(max(dot(-v,sunDir),0.),6.)*(1.-rim);
  vec3 c=mix(vec3(0.52,0.57,0.66),vec3(1.),lit)*mix(0.68,1.,smoothstep(-0.6,0.6,vY));
  c=c*mix(vec3(1.),sunCol,0.3)+sunCol*scat*0.7;
  float f=1.-exp(-fogD*fogD*d*d);c=mix(c,fogCol,f*0.85);a*=1.-f*0.5;
  gl_FragColor=vec4(c,a);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`});
const clouds=new THREE.InstancedMesh(new THREE.SphereGeometry(1,18,12),cloudMat,1100);
clouds.frustumCulled=false;
{
  const m=new THREE.Matrix4(),q=new THREE.Quaternion(),v=new THREE.Vector3(),s=new THREE.Vector3(),o=new THREE.Vector3(),Y=new THREE.Vector3(0,1,0);let i=0;
  // low broken stratocumulus deck: wide flat puffs, slight vertical jitter
  for(let c=0;c<120&&i<1100;c++){const cx=(Math.random()-0.5)*13000,cy=760+Math.random()*500,cz=(Math.random()-0.5)*13000;
    q.setFromAxisAngle(Y,Math.random()*Math.PI);const n=6+Math.floor(Math.random()*3);
    for(let k=0;k<n&&i<1100;k++){o.set((Math.random()-0.5)*700,(Math.random()-0.5)*40,(Math.random()-0.5)*380).applyQuaternion(q);
      v.set(cx,cy,cz).add(o);const w=160+Math.random()*260;s.set(w,w*(0.16+Math.random()*0.14),w*(0.6+Math.random()*0.4));
      m.compose(v,q,s);clouds.setMatrixAt(i++,m);}}
  // high thin sheets
  for(let c=0;c<40&&i<1100;c++){const cx=(Math.random()-0.5)*13000,cy=2000+Math.random()*500,cz=(Math.random()-0.5)*13000;
    q.setFromAxisAngle(Y,Math.random()*Math.PI);
    for(let k=0;k<4&&i<1100;k++){o.set((Math.random()-0.5)*1400,(Math.random()-0.5)*30,(Math.random()-0.5)*600).applyQuaternion(q);
      v.set(cx,cy,cz).add(o);const w=700+Math.random()*900;s.set(w,w*0.05,w*(0.4+Math.random()*0.4));
      m.compose(v,q,s);clouds.setMatrixAt(i++,m);}}
  clouds.count=i;scene.add(clouds);
}

// ---------- jets ----------
interface JetDef{id:string;name:string;role:string;speed:number;turn:number;armor:number;msl:number}
const JETS:JetDef[]=[
 {id:'eagle',name:'EAGLE',role:'F-15-like · twin-tail air superiority',speed:1.0,turn:1.0,armor:100,msl:24},
 {id:'viper',name:'VIPER',role:'F-16-like · agile single-engine',speed:0.95,turn:1.25,armor:80,msl:20},
 {id:'hornet',name:'HORNET',role:'F/A-18-like · carrier multirole',speed:0.97,turn:1.12,armor:90,msl:26},
 {id:'tomcat',name:'TOMCAT',role:'F-14-like · swing-wing interceptor',speed:1.12,turn:0.85,armor:105,msl:28},
 {id:'warthog',name:'WARTHOG',role:'A-10-like · ground attack, heavy gun',speed:0.72,turn:0.95,armor:160,msl:18},
 {id:'raptor',name:'RAPTOR',role:'F-22-like · stealth dominance',speed:1.08,turn:1.18,armor:95,msl:22},
];
const draco=new DRACOLoader();draco.setDecoderPath('draco/');
const loader=new GLTFLoader();loader.setDRACOLoader(draco);
const jetTemplates:THREE.Group[]=[];let triCount=0;
async function loadJets(){
  for(const j of JETS){
    let g:Awaited<ReturnType<typeof loader.loadAsync>>|null=null,v3=false;
    try{g=await loader.loadAsync(`models/${j.id}.glb`);v3=true;}catch(e){console.warn('v3 fallback',j.id,e);}
    if(!g)g=await loader.loadAsync(`models/jet_${j.id}.glb`);
    if(v3){ // v3 lofted jet: hide LODs + gear in flight, apply panel-line atlas to Skin
      g.scene.traverse(o=>{if(/LOD[12]|Gear/.test(o.name))o.visible=false;});
      const tl=new THREE.TextureLoader();
      const alb=await tl.loadAsync(`tex/${j.id}_albedo.png`);alb.colorSpace=THREE.SRGBColorSpace;alb.anisotropy=8;
      const nrm=await tl.loadAsync(`tex/${j.id}_normal.png`);const rgh=await tl.loadAsync(`tex/${j.id}_rough.png`);
      g.scene.traverse(o=>{const m=(o as THREE.Mesh).material as THREE.MeshStandardMaterial|undefined;if(m&&m.name==='Skin'){m.map=alb;m.normalMap=nrm;m.roughnessMap=rgh;m.roughness=1;m.metalness=0.08;m.color.set(0xffffff);m.needsUpdate=true;}});
      g.scene.updateMatrixWorld(true);const ck3=g.scene.getObjectByName('Cockpit');if(ck3){const b=new THREE.Box3().setFromObject(ck3),c=b.getCenter(new THREE.Vector3());g.scene.userData.eye=[0,b.max.y-0.25,c.z+0.3];}else g.scene.userData.eye=[0,1.05,-4.2];g.scene.userData.len=new THREE.Box3().setFromObject(g.scene).getSize(new THREE.Vector3()).z;
      g.scene.traverse(o=>{if((o as THREE.Mesh).isMesh&&o.visible){o.castShadow=true;const geo=(o as THREE.Mesh).geometry;triCount+=(geo.index?geo.index.count:geo.attributes.position.count)/3;}});
      jetTemplates.push(g.scene);continue;
    }
    g.scene.updateMatrixWorld(true);
    for(const name of ['Exterior','Cockpit']){const grp=g.scene.getObjectByName(name);if(grp)mergeByMaterial(grp);}
    // cockpit eye point from the Cockpit group's bounds (nose is -Z); stored as array so clone() keeps it
    g.scene.updateMatrixWorld(true);
    const ck=g.scene.getObjectByName('Cockpit');
    if(ck){const b=new THREE.Box3().setFromObject(ck),c=b.getCenter(new THREE.Vector3());
      g.scene.userData.eye=[c.x,b.min.y+(b.max.y-b.min.y)*0.78,c.z+(b.max.z-b.min.z)*0.12];
      // MFD/screen emissives come out of Blender far too hot (blown white under bloom): cap peak emissive
      // and darken the base so the screen reads as a lit display, not a lamp. Runtime fix, no GLB regen needed.
      const seen=new Set<THREE.Material>();
      ck.traverse(o=>{const mm=(o as THREE.Mesh).material as THREE.MeshStandardMaterial|undefined;if(!mm||!mm.emissive||seen.has(mm))return;seen.add(mm);
        const peak=Math.max(mm.emissive.r,mm.emissive.g,mm.emissive.b)*mm.emissiveIntensity;
        if(peak>0.45){mm.emissiveIntensity*=0.45/peak;mm.color.multiplyScalar(0.3);mm.roughness=Math.min(mm.roughness,0.3);}});}
    const ex=g.scene.getObjectByName('Exterior');
    g.scene.userData.len=ex?new THREE.Box3().setFromObject(ex).getSize(new THREE.Vector3()).z:18;
    g.scene.traverse(o=>{if((o as THREE.Mesh).isMesh){o.castShadow=true;const geo=(o as THREE.Mesh).geometry;triCount+=(geo.index?geo.index.count:geo.attributes.position.count)/3;}});
    jetTemplates.push(g.scene);
  }
}
// Collapse every mesh under a part group (Exterior/Cockpit) into one mesh per material:
// ~300 draw calls per jet -> ~10. The group node itself stays, so setCockpit() and clone(true) still work.
function mergeByMaterial(grp:THREE.Object3D){
  grp.updateWorldMatrix(true,true); // matrixWorld must be current before baking transforms
  const inv=new THREE.Matrix4().copy(grp.matrixWorld).invert();
  const buckets=new Map<THREE.Material,THREE.BufferGeometry[]>();const meshes:THREE.Mesh[]=[];
  grp.traverse(o=>{const m=o as THREE.Mesh;if(!m.isMesh||Array.isArray(m.material))return;
    const geo=dequantize(m.geometry.clone()).applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv,m.matrixWorld));
    const list=buckets.get(m.material)??[];list.push(geo);buckets.set(m.material,list);meshes.push(m);});
  if(meshes.length<2)return;
  const merged:THREE.Mesh[]=[];
  for(const [mat,geos] of buckets){
    // mergeGeometries needs identical attribute sets and consistent indexing
    const common=Object.keys(geos[0].attributes).filter(k=>geos.every(g=>k in g.attributes));
    const allIndexed=geos.every(g=>g.index);
    const norm=geos.map(g=>{let x=allIndexed?g:(g.index?g.toNonIndexed():g);
      for(const k of Object.keys(x.attributes))if(!common.includes(k))x.deleteAttribute(k);
      for(const k of common){const a=x.attributes[k];if((a as THREE.InterleavedBufferAttribute).isInterleavedBufferAttribute)x.setAttribute(k,(a as THREE.InterleavedBufferAttribute).clone());}
      x.morphAttributes={};return x;});
    const out=mergeGeometries(norm,false);norm.forEach(g=>g.dispose());
    if(!out){console.warn('merge failed for',grp.name,(mat as THREE.Material).name);return;}
    const mesh=new THREE.Mesh(out,mat);mesh.name=`${grp.name}_${(mat as THREE.Material).name||'mat'}`;merged.push(mesh);
  }
  for(const m of meshes){m.removeFromParent();m.geometry.dispose();}
  // drop now-empty helper nodes left under the group
  for(const c of [...grp.children])if(!(c as THREE.Mesh).isMesh&&c.children.length===0)grp.remove(c);
  for(const m of merged)grp.add(m);
}
// applyMatrix4 on int/normalized (quantized) attributes truncates to garbage — expand to Float32 first
function dequantize(g:THREE.BufferGeometry){
  for(const k of ['position','normal','tangent']){const a=g.attributes[k];if(!a)continue;
    if(a.array instanceof Float32Array&&!a.normalized&&!(a as THREE.InterleavedBufferAttribute).isInterleavedBufferAttribute)continue;
    const n=a.count,s=a.itemSize,f=new Float32Array(n*s);
    for(let i=0;i<n;i++){f[i*s]=a.getX(i);if(s>1)f[i*s+1]=a.getY(i);if(s>2)f[i*s+2]=a.getZ(i);if(s>3)f[i*s+3]=a.getW(i);}
    g.setAttribute(k,new THREE.BufferAttribute(f,s));}
  return g;
}
// Models face -Z (Blender +Y nose, exported Y-up); Object3D.getWorldDirection returns +Z, so negate.
function noseDir(o:THREE.Object3D,out:THREE.Vector3){return o.getWorldDirection(out).negate();}
function cloneJet(i:number){const c=jetTemplates[i].clone(true);c.traverse(o=>{if((o as THREE.Mesh).isMesh)o.castShadow=true;});return c;}
function setCockpit(jet:THREE.Object3D,on:boolean){
  jet.traverse(o=>{if(o.name==='Cockpit')o.visible=on;if(o.name==='Exterior')o.visible=!on;});
}
// ---------- particles ----------
const PMAX=5000,pPos=new Float32Array(PMAX*3),pCol=new Float32Array(PMAX*3),pVel=new Float32Array(PMAX*3),pLife=new Float32Array(PMAX);
let pHead=0;
const pGeo=new THREE.BufferGeometry();
pGeo.setAttribute('position',new THREE.BufferAttribute(pPos,3));pGeo.setAttribute('color',new THREE.BufferAttribute(pCol,3));
const points=new THREE.Points(pGeo,new THREE.PointsMaterial({size:7,vertexColors:true,transparent:true,opacity:0.9,depthWrite:false,sizeAttenuation:true}));
points.frustumCulled=false;scene.add(points);
const tmpC=new THREE.Color();
function spawnP(p:THREE.Vector3,v:THREE.Vector3,life:number,color:number,spread=0){
  const i=pHead;pHead=(pHead+1)%PMAX;
  pPos.set([p.x,p.y,p.z],i*3);pVel.set([v.x+(Math.random()-0.5)*spread,v.y+(Math.random()-0.5)*spread,v.z+(Math.random()-0.5)*spread],i*3);
  tmpC.set(color);pCol.set([tmpC.r,tmpC.g,tmpC.b],i*3);pLife[i]=life;
}
function explode(p:THREE.Vector3,big=1){
  for(let k=0;k<130*big;k++){const v=new THREE.Vector3((Math.random()-0.5),Math.random()*0.8,(Math.random()-0.5)).multiplyScalar(90*big);
    spawnP(p,v,0.7+Math.random()*1.1,[0xffa030,0xff5522,0xffd76a,0x555555][k%4],40);}
  flash.position.copy(p);flash.intensity=9000*big;
}
const flash=new THREE.PointLight(0xff9040,0,1600,1.8);scene.add(flash);
// tracers
interface Tracer{line:THREE.Line;life:number}
const tracers:Tracer[]=[];
for(let i=0;i<60;i++){const g=new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(),new THREE.Vector3()]);
  const l=new THREE.Line(g,new THREE.LineBasicMaterial({color:0xffe28a,transparent:true,opacity:0.95}));l.visible=false;l.frustumCulled=false;scene.add(l);tracers.push({line:l,life:0});}
let trHead=0;
function tracer(a:THREE.Vector3,b:THREE.Vector3){const t=tracers[trHead];trHead=(trHead+1)%tracers.length;
  const p=t.line.geometry.attributes.position;p.setXYZ(0,a.x,a.y,a.z);p.setXYZ(1,b.x,b.y,b.z);p.needsUpdate=true;t.line.visible=true;t.life=0.07;}
// ---------- entities ----------
interface Ent{obj:THREE.Object3D;hp:number;maxHp:number;kind:'enemy'|'ground'|'ally';name:string;vel:THREE.Vector3;speed:number;fireT:number;dead:boolean;score:number;radius:number;phase:number}
const enemies:Ent[]=[],ground:Ent[]=[],allies:Ent[]=[];
const std=(c:number,r=0.6,m=0.3)=>new THREE.MeshStandardMaterial({color:c,roughness:r,metalness:m});
function buildGroundTargets(){
  const defs:{name:string;pos:[number,number];kind:string;hp:number;score:number}[]=[
    {name:'DESTROYER',pos:[-2400,-1400],kind:'ship',hp:220,score:1000},{name:'DESTROYER',pos:[-3000,600],kind:'ship',hp:220,score:1000},
    {name:'CRUISER',pos:[-1900,2100],kind:'ship',hp:300,score:1500},
    {name:'SAM SITE',pos:[900,-1900],kind:'sam',hp:90,score:600},{name:'SAM SITE',pos:[2300,900],kind:'sam',hp:90,score:600},
    {name:'RADAR',pos:[3200,-600],kind:'radar',hp:80,score:500},{name:'FUEL DEPOT',pos:[1800,1700],kind:'depot',hp:140,score:800},
    {name:'AA TOWER',pos:[600,400],kind:'tower',hp:100,score:600},
  ];
  for(const d of defs){
    const g=new THREE.Group();const [x,z]=d.pos;const gy=d.kind==='ship'?0:terrainH(x,z);
    if(d.kind==='ship'){
      const hull=new THREE.Mesh(new THREE.BoxGeometry(46,20,240),std(0x5a6672,0.55,0.5));hull.position.y=8;g.add(hull);
      const bow=new THREE.Mesh(new THREE.ConeGeometry(23,70,4),std(0x5a6672,0.55,0.5));bow.rotation.set(Math.PI/2,Math.PI/4,0);bow.position.set(0,8,-150);bow.scale.y=1;g.add(bow);
      const sup=new THREE.Mesh(new THREE.BoxGeometry(34,42,70),std(0x6b7885));sup.position.set(0,38,10);g.add(sup);
      const mast=new THREE.Mesh(new THREE.CylinderGeometry(2,3,70,8),std(0x333a42));mast.position.set(0,90,0);g.add(mast);
      for(const tz of[-85,75]){const tur=new THREE.Mesh(new THREE.BoxGeometry(26,14,34),std(0x4a545e));tur.position.set(0,24,tz);g.add(tur);
        const gun=new THREE.Mesh(new THREE.CylinderGeometry(2,2,52,8),std(0x22282e));gun.rotation.x=Math.PI/2-0.25;gun.position.set(0,32,tz-30);g.add(gun);}
      g.rotation.y=Math.random()*Math.PI;
    }else if(d.kind==='sam'||d.kind==='radar'){
      const base=new THREE.Mesh(new THREE.CylinderGeometry(42,50,16,10),std(0x6a6f5e,0.85,0.05));base.position.y=8;g.add(base);
      const truck=new THREE.Mesh(new THREE.BoxGeometry(20,14,44),std(0x55604c,0.8,0.1));truck.position.y=22;g.add(truck);
      if(d.kind==='sam'){for(let i=0;i<4;i++){const tube=new THREE.Mesh(new THREE.CylinderGeometry(4,4,46,10),std(0x77806a));
        tube.position.set(-9+(i%2)*18,42,-8+Math.floor(i/2)*16);tube.rotation.x=-0.7;g.add(tube);}}
      else{const dish=new THREE.Mesh(new THREE.SphereGeometry(30,20,12,0,Math.PI*2,0,Math.PI/2.4),std(0xd8dee2,0.4,0.4));
        dish.position.y=34;dish.rotation.x=2.2;dish.name='dish';g.add(dish);}
    }else if(d.kind==='depot'){
      for(let i=0;i<5;i++){const tank=new THREE.Mesh(new THREE.CylinderGeometry(26,26,34,20),std(0xb8bcc0,0.35,0.7));
        tank.position.set((i%3-1)*62,17,Math.floor(i/3)*62-30);g.add(tank);}
    }else{
      const tw=new THREE.Mesh(new THREE.CylinderGeometry(14,20,120,10),std(0x7a7f85));tw.position.y=60;g.add(tw);
      const cab=new THREE.Mesh(new THREE.BoxGeometry(38,20,38),std(0x4a545e));cab.position.y=128;g.add(cab);
      const gun=new THREE.Mesh(new THREE.CylinderGeometry(2.4,2.4,60,8),std(0x22282e));gun.rotation.z=1.1;gun.position.set(24,140,0);g.add(gun);
    }
    g.traverse(o=>{if((o as THREE.Mesh).isMesh){o.castShadow=true;o.receiveShadow=true;}});
    g.position.set(x,gy,z);scene.add(g);
    ground.push({obj:g,hp:d.hp,maxHp:d.hp,kind:'ground',name:d.name,vel:new THREE.Vector3(),speed:0,fireT:2+Math.random()*3,dead:false,score:d.score,radius:d.kind==='ship'?95:55,phase:Math.random()*9});
  }
}

// ---------- missiles ----------
interface Missile{obj:THREE.Group;vel:THREE.Vector3;target:Ent|null;hostile:boolean;life:number;active:boolean;decoy:boolean}
const missiles:Missile[]=[];
{
  for(let i=0;i<40;i++){
    const g=new THREE.Group();
    const body=new THREE.Mesh(new THREE.CylinderGeometry(0.32,0.32,4.6,12),std(0xe8ecee,0.35,0.5));body.rotation.x=Math.PI/2;g.add(body);
    // lookAt() aims +Z along velocity, so the nose sits at +Z and the flame trails at -Z
    const tip=new THREE.Mesh(new THREE.ConeGeometry(0.32,1.1,12),std(0x333a42));tip.rotation.x=Math.PI/2;tip.position.z=2.85;g.add(tip);
    const flame=new THREE.Mesh(new THREE.ConeGeometry(0.42,2.4,12),new THREE.MeshBasicMaterial({color:0xffa030,transparent:true,opacity:0.9}));
    flame.rotation.x=-Math.PI/2;flame.position.z=-3.4;g.add(flame);
    g.visible=false;scene.add(g);
    missiles.push({obj:g,vel:new THREE.Vector3(),target:null,hostile:false,life:0,active:false,decoy:false});
  }
}
function fireMissile(from:THREE.Vector3,dir:THREE.Vector3,target:Ent|null,hostile:boolean){
  const m=missiles.find(x=>!x.active);if(!m)return;
  m.active=true;m.hostile=hostile;m.target=target;m.life=14;m.decoy=false;
  m.obj.position.copy(from);m.vel.copy(dir).multiplyScalar(240);m.obj.visible=true;
  sfx('missile');
}
// ---------- audio ----------
let AC:AudioContext|null=null,engineOsc:OscillatorNode|null=null,engineGain:GainNode|null=null;
function audio(){if(AC)return;try{AC=new AudioContext();
  engineOsc=AC.createOscillator();engineOsc.type='sawtooth';engineOsc.frequency.value=70;
  const f=AC.createBiquadFilter();f.type='lowpass';f.frequency.value=420;
  engineGain=AC.createGain();engineGain.gain.value=0.0;
  engineOsc.connect(f).connect(engineGain).connect(AC.destination);engineOsc.start();}catch{}}
function sfx(kind:string){if(!AC)return;const t=AC.currentTime;
  if(kind==='gun'){const o=AC.createOscillator(),g=AC.createGain();o.type='square';o.frequency.setValueAtTime(190,t);o.frequency.exponentialRampToValueAtTime(60,t+0.06);
    g.gain.setValueAtTime(0.08,t);g.gain.exponentialRampToValueAtTime(0.001,t+0.07);o.connect(g).connect(AC.destination);o.start(t);o.stop(t+0.08);}
  else if(kind==='explosion'||kind==='missile'){const len=AC.sampleRate*(kind==='explosion'?0.7:0.35),buf=AC.createBuffer(1,len,AC.sampleRate),d=buf.getChannelData(0);
    for(let i=0;i<len;i++)d[i]=(Math.random()*2-1)*(1-i/len);
    const src=AC.createBufferSource();src.buffer=buf;const f=AC.createBiquadFilter();f.type='lowpass';f.frequency.value=kind==='explosion'?320:1400;
    const g=AC.createGain();g.gain.value=kind==='explosion'?0.5:0.16;src.connect(f).connect(g).connect(AC.destination);src.start();}
  else if(kind==='lock'){const o=AC.createOscillator(),g=AC.createGain();o.type='sine';o.frequency.value=1320;g.gain.value=0.05;o.connect(g).connect(AC.destination);o.start(t);o.stop(t+0.09);}
}
// ---------- game state ----------
type State='menu'|'playing'|'paused'|'over';
let state:State='menu';
let selected=Number(params.get('jet')??5);if(selected<0||selected>5)selected=5;
let player:THREE.Group|null=null,preview:THREE.Group|null=null;
let speed=210,throttle=0.62,damage=0,score=0,mslLeft=24,flrLeft=12,timeLeft=600,kills=0;
let camMode=params.get('cam')==='cockpit'?1:0; // 0 chase 1 cockpit
let lockTarget:Ent|null=null,lockProgress=0,gunT=0,flareT=0,shake=0,toastT=0;
const keys=new Set<string>();
const fwd=new THREE.Vector3(),tmpV=new THREE.Vector3(),tmpV2=new THREE.Vector3(),tmpQ=new THREE.Quaternion();
function toast(msg:string){$('toast').textContent=msg;toastT=2.2;}
function allTargets():Ent[]{return [...enemies,...ground].filter(e=>!e.dead);}
function damageEnt(e:Ent,dmg:number){
  if(e.dead)return;e.hp-=dmg;
  if(e.hp<=0){e.dead=true;kills++;score+=e.score;explode(e.obj.position,e.kind==='ground'?2.2:1.3);sfx('explosion');
    toast(`${e.name} DESTROYED +${e.score}`);
    if(e.kind==='ground'){e.obj.traverse(o=>{const m=(o as THREE.Mesh).material as THREE.MeshStandardMaterial;if(m&&m.color)m.color.multiplyScalar(0.35);});}
    else e.obj.visible=false;
    if(lockTarget===e){lockTarget=null;lockProgress=0;}
    checkEnd();
  }
}
function hurtPlayer(dmg:number){if(state!=='playing')return;damage+=dmg;shake=Math.min(1,shake+dmg/28);
  if(damage>=100){damage=100;explode(player!.position,1.6);endGame(false,'AIRCRAFT LOST');}}
function checkEnd(){if(state==='playing'&&allTargets().length===0)endGame(true,'ALL TARGETS DESTROYED');}
function endGame(win:boolean,why:string){
  state='over';score+=win?Math.round(timeLeft)*5:0;
  $('go-kicker').textContent=win?'MISSION COMPLETE':'MISSION FAILED';
  $('go-title').textContent=win?'RETURN TO BASE':'DOWN';
  $('final').textContent=`${why} · Score ${score} · Kills ${kills} · Damage ${Math.round(damage)}% · Time left ${fmtTime(timeLeft)}`;
  $('gameover').classList.remove('hidden');$('hud').classList.add('hidden');$('touch').classList.add('hidden');
  const best=Number(localStorage.getItem('skyrift-best')||0);
  if(score>best)localStorage.setItem('skyrift-best',String(score));
  if(engineGain)engineGain.gain.value=0;
}
function fmtTime(s:number){s=Math.max(0,Math.ceil(s));return `${Math.floor(s/60)}:${String(s%60).padStart(2,'0')}`;}
function clearEntities(){
  for(const e of [...enemies,...ground,...allies])scene.remove(e.obj);
  enemies.length=0;ground.length=0;allies.length=0;
  for(const m of missiles){m.active=false;m.obj.visible=false;}
  if(player){scene.remove(player);player=null;}
}
function startMission(){
  audio();if(AC&&AC.state==='suspended')AC.resume();
  clearEntities();if(preview){scene.remove(preview);preview=null;}
  const def=JETS[selected];
  player=cloneJet(selected);player.position.set(-4200,720,2600);
  player.quaternion.setFromEuler(new THREE.Euler(0,-Math.PI/2.4,0));scene.add(player);setCockpit(player,camMode===1);
  speed=230;throttle=0.62;damage=0;score=0;kills=0;timeLeft=600;mslLeft=def.msl;flrLeft=12;lockTarget=null;lockProgress=0;
  // enemies
  const names=['MIG-29','SU-35','MIG-29','SU-57','MIG-31','SU-35'];
  for(let i=0;i<6;i++){
    const o=cloneJet([1,5,0,5,3,2][i]);setCockpit(o,false);
    o.position.set(800+Math.random()*2600,650+Math.random()*700,-2600+Math.random()*4200);
    o.quaternion.setFromEuler(new THREE.Euler(0,Math.random()*6.28,0));scene.add(o);
    enemies.push({obj:o,hp:100,maxHp:100,kind:'enemy',name:names[i],vel:new THREE.Vector3(),speed:205+Math.random()*45,fireT:3+Math.random()*5,dead:false,score:750,radius:26,phase:Math.random()*9});
  }
  for(let i=0;i<2;i++){
    const o=cloneJet(selected);setCockpit(o,false);scene.add(o);
    o.position.copy(ALLY_OFF[i]).applyQuaternion(player.quaternion).add(player.position);o.quaternion.copy(player.quaternion);
    allies.push({obj:o,hp:100,maxHp:100,kind:'ally',name:'ALLY',vel:new THREE.Vector3(),speed:0,fireT:9,dead:false,score:0,radius:20,phase:i});
  }
  buildGroundTargets();
  setTOD(($('tod') as HTMLSelectElement).value);
  $('menu').classList.add('hidden');$('gameover').classList.add('hidden');$('hud').classList.remove('hidden');
  if('ontouchstart' in window)$('touch').classList.remove('hidden');
  camQ.copy(player.quaternion);state='playing';toast('MISSION START');
}
function showMenu(){
  clearEntities();state='menu';
  $('menu').classList.remove('hidden');$('gameover').classList.add('hidden');$('hud').classList.add('hidden');$('touch').classList.add('hidden');
  setPreview(selected);
  const best=localStorage.getItem('skyrift-best');$('best').textContent=best?`BEST SCORE ${best}`:'';
}
function setPreview(i:number){
  if(preview)scene.remove(preview);
  preview=cloneJet(i);setCockpit(preview,false);preview.position.copy(PREVIEW_POS);preview.rotation.y=2.6;scene.add(preview);
}
// Hangar shot: jet hovers over open ocean west of the coast; camera sits seaward looking east so
// the coastline + mountains form the backdrop, with the aim point pushed left so the jet fills the right side.
const PREVIEW_POS=new THREE.Vector3(-3300,150,700);
const menuDir=new THREE.Vector3(),menuRight=new THREE.Vector3(),menuAim=new THREE.Vector3();

// ---------- input ----------
addEventListener('keydown',e=>{keys.add(e.code);
  if(e.code==='KeyC'&&state==='playing'){camMode=1-camMode;if(player)setCockpit(player,camMode===1);}
  if(e.code==='KeyP'||e.code==='Escape')togglePause();
  if(e.code==='KeyF')tryMissile();
  if(e.code==='KeyG')tryFlare();
  if(['Space','ArrowUp','ArrowDown'].includes(e.code))e.preventDefault();
});
addEventListener('keyup',e=>keys.delete(e.code));
function togglePause(){if(state==='playing'){state='paused';toast('PAUSED — P TO RESUME');}else if(state==='paused'){state='playing';toast('');}}
$('pause-btn').addEventListener('click',togglePause);
function bindTouch(id:string,code:string){const el=$(id);
  el.addEventListener('touchstart',e=>{e.preventDefault();keys.add(code);if(code==='KeyF')tryMissile();if(code==='KeyG')tryFlare();},{passive:false});
  el.addEventListener('touchend',()=>keys.delete(code));}
bindTouch('t-left','KeyA');bindTouch('t-right','KeyD');bindTouch('t-up','KeyW');bindTouch('t-down','KeyS');
bindTouch('t-gun','Space');bindTouch('t-msl','KeyF');bindTouch('t-flr','KeyG');bindTouch('t-boost','ShiftLeft');
// drag steer
let dragX=0,dragY=0,dragging=false,lastPX=0,lastPY=0;
canvas.addEventListener('pointerdown',e=>{dragging=true;lastPX=e.clientX;lastPY=e.clientY;});
addEventListener('pointerup',()=>{dragging=false;dragX=0;dragY=0;});
addEventListener('pointermove',e=>{if(!dragging)return;dragX=THREE.MathUtils.clamp((e.clientX-lastPX)/60,-1,1);dragY=THREE.MathUtils.clamp((e.clientY-lastPY)/60,-1,1);lastPX=e.clientX;lastPY=e.clientY;});
function tryMissile(){
  if(state!=='playing'||!player||mslLeft<=0)return;
  if(!lockTarget||lockProgress<1){toast('NO LOCK');return;}
  mslLeft--;noseDir(player,fwd);
  tmpV.copy(player.position).addScaledVector(fwd,14);tmpV.y-=2;
  fireMissile(tmpV.clone(),fwd.clone(),lockTarget,false);lockProgress=0.35;
}
function tryFlare(){
  if(state!=='playing'||!player||flrLeft<=0||flareT>0)return;
  flrLeft--;flareT=0.8;
  for(let i=0;i<14;i++){tmpV.set((Math.random()-0.5)*60,-40-Math.random()*40,(Math.random()-0.5)*60);
    spawnP(player.position,tmpV,1.6,0xffd76a,10);}
  for(const m of missiles)if(m.active&&m.hostile&&Math.random()<0.85)m.decoy=true;
  toast('FLARES');
}
// ---------- update ----------
// Chase rig: camera rides rigidly in a lagged copy of the jet's orientation (no positional lag, so the jet
// never drifts away at speed). Jet sits large, lower-center; rotation lag lets it bank/pitch inside the frame.
const camQ=new THREE.Quaternion(),camUpV=new THREE.Vector3(),camFwd=new THREE.Vector3();
// wingmen: wide and behind the player, outside the chase frame unless turning
const ALLY_OFF=[new THREE.Vector3(-95,6,55),new THREE.Vector3(95,6,55)];
function updatePlayer(dt:number){
  if(!player)return;const def=JETS[selected];
  const pitch=((keys.has('KeyW')||keys.has('ArrowUp'))?1:0)-((keys.has('KeyS')||keys.has('ArrowDown'))?1:0)-dragY;
  const roll=((keys.has('KeyA')||keys.has('ArrowLeft'))?1:0)-((keys.has('KeyD')||keys.has('ArrowRight'))?1:0)-dragX;
  const yaw=((keys.has('KeyQ'))?1:0)-((keys.has('KeyE'))?1:0);
  const burner=keys.has('ShiftLeft')||keys.has('ShiftRight');
  if(keys.has('KeyR'))throttle=Math.min(1,throttle+dt*0.5);
  if(keys.has('KeyT'))throttle=Math.max(0.25,throttle-dt*0.5);
  const targetSpeed=(120+throttle*230+(burner?150:0))*def.speed;
  speed+=(targetSpeed-speed)*Math.min(1,dt*(burner?0.9:0.45));
  const authority=THREE.MathUtils.clamp(speed/220,0.35,1.15)*def.turn;
  const e=new THREE.Euler(pitch*0.85*authority*dt,roll*0.28*authority*dt+yaw*0.5*dt,roll*1.9*authority*dt,'XYZ');
  // local rotation: pitch X (+ = nose up, W/Up), yaw Y, roll Z (nose -Z)
  tmpQ.setFromEuler(new THREE.Euler(pitch*0.8*authority*dt,(roll*0.32+yaw*0.55)*authority*dt,roll*2.0*authority*dt,'YXZ'));
  player.quaternion.multiply(tmpQ).normalize();
  noseDir(player,fwd);
  player.position.addScaledVector(fwd,speed*dt);
  if(speed<135){player.position.y-=(135-speed)*dt*0.55;if(Math.random()<0.3)$('warn').textContent='STALL';}
  const groundY=Math.max(terrainH(player.position.x,player.position.z),0);
  if(player.position.y<groundY+14){player.position.y=groundY+14;hurtPlayer(38*dt*10);toast('TERRAIN IMPACT');}
  if(player.position.y>2600)player.position.y=2600;
  const rr=Math.hypot(player.position.x,player.position.z);
  if(rr>6800){tmpV.copy(player.position).setY(0).normalize();player.position.addScaledVector(tmpV,-(rr-6800));toast('RETURN TO COMBAT AREA');}
  // afterburner + contrails
  if(burner){tmpV.copy(player.position).addScaledVector(fwd,-11);
    for(let i=0;i<3;i++)spawnP(tmpV,tmpV2.copy(fwd).multiplyScalar(-160),0.32,0xff9040,26);}
  if(speed>250||Math.abs(roll)>0.5){
    const right=tmpV2.set(1,0,0).applyQuaternion(player.quaternion);
    for(const s of[-1,1]){tmpV.copy(player.position).addScaledVector(right,s*6.5).addScaledVector(fwd,2);
      spawnP(tmpV,new THREE.Vector3(0,-2,0),1.5,0xffffff,1.5);}}
  if(engineOsc&&engineGain){engineOsc.frequency.value=55+speed*0.32+(burner?55:0);engineGain.gain.value=0.028+(burner?0.03:0);}
  camera.fov+=(((burner)?72:62)-camera.fov)*dt*3;camera.updateProjectionMatrix();
  // gun
  gunT-=dt;
  if(keys.has('Space')&&gunT<=0){gunT=def.id==='warthog'?0.045:0.085;sfx('gun');shake=Math.min(1,shake+0.05);
    const from=player.position.clone().addScaledVector(fwd,12);
    let best:Ent|null=null,bestScore=0.035;
    for(const t of allTargets()){tmpV.copy(t.obj.position).sub(from);const d=tmpV.length();if(d>2600)continue;
      const ang=tmpV.normalize().angleTo(fwd);const sc=ang-Math.atan2(t.radius,d);
      if(sc<bestScore){bestScore=sc;best=t;}}
    const end=best?best.obj.position.clone().add(new THREE.Vector3((Math.random()-0.5)*16,(Math.random()-0.5)*12,(Math.random()-0.5)*16))
      :from.clone().addScaledVector(fwd,1800);
    tracer(from,end);
    if(best){spawnP(end,new THREE.Vector3(),0.4,0xffd76a,60);damageEnt(best,def.id==='warthog'?16:9);score+=5;}
  }
  flareT=Math.max(0,flareT-dt);
  // lock-on: nearest target in forward cone
  let cand:Ent|null=null,candAng=0.42;
  for(const t of allTargets()){tmpV.copy(t.obj.position).sub(player.position);const d=tmpV.length();if(d>5200||d<60)continue;
    const ang=tmpV.normalize().angleTo(fwd);if(ang<candAng){candAng=ang;cand=t;}}
  if(cand){if(cand===lockTarget)lockProgress=Math.min(1,lockProgress+dt/1.1);
    else{lockTarget=cand;lockProgress=0.12;}}
  else{lockProgress=Math.max(0,lockProgress-dt*0.7);if(lockProgress===0)lockTarget=null;}
  if(lockTarget&&lockProgress>=1&&Math.random()<dt*2)sfx('lock');
  // camera
  if(camMode===1){
    const eye=player.userData.eye as number[]|undefined;
    tmpV.set(...((eye??[0,1.55,-1.2]) as [number,number,number])).applyQuaternion(player.quaternion).add(player.position);
    camera.position.copy(tmpV);
    tmpV2.copy(player.position).addScaledVector(fwd,400);camera.up.set(0,1,0).applyQuaternion(player.quaternion);camera.lookAt(tmpV2);
  }else{
    const L=(player.userData.len as number)||18;
    camQ.slerp(player.quaternion,1-Math.exp(-dt*7));
    camUpV.set(0,1,0).applyQuaternion(camQ);camFwd.set(0,0,-1).applyQuaternion(camQ);
    camera.up.set(0,1,0).lerp(camUpV,0.55).normalize(); // partial horizon roll
    camera.position.set(0,L*0.24,L*1.05).applyQuaternion(camQ).add(player.position);
    if(shake>0){camera.position.x+=(Math.random()-0.5)*shake*1.2;camera.position.y+=(Math.random()-0.5)*shake*1.2;}
    // aim above/ahead of the jet so it lands ~70% down the frame
    tmpV2.copy(player.position).addScaledVector(camFwd,L*6).addScaledVector(camUpV,L*0.42);camera.lookAt(tmpV2);
  }
  shake=Math.max(0,shake-dt*2.4);
  sun.target.position.copy(player.position);
  sun.position.copy(player.position).add(tmpV.set(-3500,1400,-5200).multiplyScalar(0.35));
}
function steerToward(e:Ent,target:THREE.Vector3,dt:number,turnRate:number){
  tmpV.copy(target).sub(e.obj.position).normalize();
  noseDir(e.obj,tmpV2);
  const axis=new THREE.Vector3().crossVectors(tmpV2,tmpV);
  const ang=tmpV2.angleTo(tmpV);
  if(axis.lengthSq()>0.0001){axis.normalize();tmpQ.setFromAxisAngle(axis,Math.min(ang,turnRate*dt));e.obj.quaternion.premultiply(tmpQ).normalize();}
  // bank visual
  e.obj.rotateZ(THREE.MathUtils.clamp(axis.y*1.4,-0.7,0.7)*dt*2);
}
function updateEntities(dt:number,t:number){
  if(!player)return;
  for(const e of enemies){if(e.dead)continue;
    const d=e.obj.position.distanceTo(player.position);
    const evading=lockTarget===e&&lockProgress>0.5;
    if(evading){tmpV.copy(e.obj.position).add(tmpV2.set(Math.sin(t*2.2+e.phase)*900,Math.cos(t*1.7+e.phase)*260,Math.cos(t*2.2+e.phase)*900));steerToward(e,tmpV,dt,1.15);}
    else if(d>420)steerToward(e,tmpV.copy(player.position).add(tmpV2.set(Math.sin(e.phase)*260,60,Math.cos(e.phase)*260)),dt,0.62);
    else steerToward(e,tmpV.copy(e.obj.position).add(tmpV2.set(Math.sin(t+e.phase)*1200,180,Math.cos(t+e.phase)*1200)),dt,0.8);
    noseDir(e.obj,tmpV);e.obj.position.addScaledVector(tmpV,e.speed*dt);
    if(e.obj.position.y<260)e.obj.position.y+=90*dt;
    if(e.obj.position.y>2100)e.obj.position.y-=90*dt;
    e.fireT-=dt;
    if(e.fireT<=0&&d<2400){e.fireT=4+Math.random()*5;
      noseDir(e.obj,tmpV);
      if(d>700&&Math.random()<0.55){fireMissile(e.obj.position.clone(),tmpV.clone(),null,true);toast('MISSILE INBOUND — FLARES [G]');}
      else if(d<1100){for(let i=0;i<5;i++)tracer(e.obj.position.clone(),player.position.clone().add(new THREE.Vector3((Math.random()-0.5)*70,(Math.random()-0.5)*50,(Math.random()-0.5)*70)));
        if(Math.random()<0.5)hurtPlayer(4+Math.random()*6);sfx('gun');}
    }
    if(Math.random()<dt*8){tmpV.copy(e.obj.position);spawnP(tmpV,new THREE.Vector3(0,-2,0),1.1,0xffffff,1);}
  }
  noseDir(player,fwd);
  allies.forEach((a,i)=>{
    tmpV.copy(ALLY_OFF[i]).applyQuaternion(player!.quaternion).add(player!.position);
    a.obj.position.addScaledVector(fwd,speed*dt); // fly with the formation, so lerp only corrects offset (no speed lag)
    a.obj.position.lerp(tmpV,1-Math.exp(-dt*1.8));
    const dc=a.obj.position.distanceTo(camera.position); // never let a wingman sweep through the lens
    if(dc<70)a.obj.position.addScaledVector(tmpV2.copy(a.obj.position).sub(camera.position).normalize(),70-dc);
    a.obj.quaternion.slerp(player!.quaternion,1-Math.exp(-dt*3));
  });
  for(const g of ground){if(g.dead){if(Math.random()<dt*6)spawnP(tmpV.copy(g.obj.position).setY(g.obj.position.y+30),new THREE.Vector3(0,26,0),2.2,0x444444,14);continue;}
    const dish=g.obj.getObjectByName('dish');if(dish)dish.rotation.y+=dt*0.8;
    const d=g.obj.position.distanceTo(player.position);g.fireT-=dt;
    if((g.name.includes('SAM')||g.name.includes('AA')||g.name.includes('DESTROYER')||g.name.includes('CRUISER'))&&g.fireT<=0&&d<3000){
      g.fireT=5+Math.random()*5;
      if(Math.random()<0.6){tmpV.copy(player.position).sub(g.obj.position).normalize();tmpV.y=Math.abs(tmpV.y)+0.35;tmpV.normalize();
        fireMissile(g.obj.position.clone().add(new THREE.Vector3(0,44,0)),tmpV.clone(),null,true);toast('SAM LAUNCH — FLARES [G]');}
      else{for(let i=0;i<6;i++)tracer(g.obj.position.clone().add(new THREE.Vector3(0,40,0)),player.position.clone().add(new THREE.Vector3((Math.random()-0.5)*90,(Math.random()-0.5)*60,(Math.random()-0.5)*90)));
        if(d<1400&&Math.random()<0.45)hurtPlayer(3+Math.random()*5);}
    }
  }
  // missiles
  for(const m of missiles){if(!m.active)continue;m.life-=dt;
    let tgtPos:THREE.Vector3|null=null;
    if(m.hostile)tgtPos=m.decoy?tmpV.set(m.obj.position.x+Math.sin(t*9)*500,m.obj.position.y-160,m.obj.position.z+Math.cos(t*9)*500):player.position;
    else if(m.target&&!m.target.dead)tgtPos=m.target.obj.position;
    if(tgtPos){tmpV2.copy(tgtPos).sub(m.obj.position).normalize();
      m.vel.lerp(tmpV2.multiplyScalar(560),Math.min(1,dt*2.6));}
    m.vel.multiplyScalar(1+dt*0.55);
    m.obj.position.addScaledVector(m.vel,dt);
    m.obj.lookAt(tmpV.copy(m.obj.position).add(m.vel));
    spawnP(m.obj.position,new THREE.Vector3(0,-3,0),0.85,0xeeeeee,2);
    let boom=m.life<=0||m.obj.position.y<Math.max(terrainH(m.obj.position.x,m.obj.position.z),0)+3;
    if(m.hostile&&player&&m.obj.position.distanceTo(player.position)<30){boom=true;hurtPlayer(17);explode(m.obj.position,0.8);}
    else if(!m.hostile&&m.target&&!m.target.dead&&m.obj.position.distanceTo(m.target.obj.position)<m.target.radius+16){
      boom=true;explode(m.obj.position,1);damageEnt(m.target,m.target.kind==='ground'?95:78);}
    if(boom){if(m.life>0)explode(m.obj.position,0.55);m.active=false;m.obj.visible=false;}
  }
}

// ---------- HUD ----------
const tboxPool:HTMLDivElement[]=[];
for(let i=0;i<18;i++){const d=document.createElement('div');d.className='tbox';d.innerHTML='<span></span>';d.style.display='none';$('targets').appendChild(d);tboxPool.push(d);}
function updateHUD(){
  if(!player)return;
  $('time').textContent=fmtTime(timeLeft);
  $('score').textContent=String(score).padStart(6,'0');
  $('objective').textContent=`TARGETS ${allTargets().length}`;
  $('speed').textContent=String(Math.round(speed*3.6));
  $('alt').textContent=String(Math.round(player.position.y));
  $('msl').textContent=String(mslLeft);$('flr').textContent=String(flrLeft);
  $('dmg').textContent=`${Math.round(damage)}%`;
  $('lock').textContent=lockTarget?(lockProgress>=1?`LOCK ${lockTarget.name} — FIRE [F]`:`LOCKING ${lockTarget.name} ${Math.round(lockProgress*100)}%`):'NO LOCK';
  const incoming=missiles.some(m=>m.active&&m.hostile&&!m.decoy);
  $('warn').textContent=incoming?'⚠ MISSILE':(speed<135?'STALL':'');
  // target boxes
  const list=allTargets().sort((a,b)=>a.obj.position.distanceToSquared(player!.position)-b.obj.position.distanceToSquared(player!.position));let bi=0;const shown:[number,number][]=[];
  for(const t of list){if(bi>=8)break;
    tmpV.copy(t.obj.position).project(camera);
    if(tmpV.z>1||tmpV.z<-1)continue;
    const x=(tmpV.x*0.5+0.5)*W,y=(-tmpV.y*0.5+0.5)*H;
    if(x<-80||x>W+80||y<-80||y>H+80)continue;
    if(shown.some(([sx,sy])=>Math.abs(sx-x)<110&&Math.abs(sy-y)<54)&&t!==lockTarget)continue;shown.push([x,y]);
    const d=tboxPool[bi++];d.style.display='block';d.style.left=x+'px';d.style.top=y+'px';
    d.className='tbox'+(t.kind==='enemy'?' enemy':'')+(t===lockTarget&&lockProgress>=1?' locked':'');
    const dist=t.obj.position.distanceTo(player.position);
    (d.firstChild as HTMLElement).textContent=`${t.name} ${dist>=1000?(dist/1000).toFixed(1)+' km':Math.round(dist)+' m'}`;
  }
  for(;bi<tboxPool.length;bi++)tboxPool[bi].style.display='none';
  // radar
  const rc=$('radar') as HTMLCanvasElement,g=rc.getContext('2d')!;
  g.clearRect(0,0,180,180);g.strokeStyle='rgba(57,255,122,.55)';
  for(const r of[30,60,88]){g.beginPath();g.arc(90,90,r,0,6.29);g.stroke();}
  g.beginPath();g.moveTo(90,0);g.lineTo(90,180);g.moveTo(0,90);g.lineTo(180,90);g.stroke();
  noseDir(player,fwd);const heading=Math.atan2(fwd.x,-fwd.z);
  const plot=(p:THREE.Vector3,color:string,s=4)=>{
    const dx=p.x-player!.position.x,dz=p.z-player!.position.z;
    const rx=dx*Math.cos(-heading)-dz*Math.sin(-heading),rz=dx*Math.sin(-heading)+dz*Math.cos(-heading);
    const x=90+THREE.MathUtils.clamp(rx/6000,-1,1)*86,y=90+THREE.MathUtils.clamp(rz/6000,-1,1)*86;
    g.fillStyle=color;g.fillRect(x-s/2,y-s/2,s,s);};
  for(const t of list)plot(t.obj.position,t.kind==='enemy'?'#ff5348':'#ffe45e',5);
  for(const a of allies)plot(a.obj.position,'#54c8ff',4);
  g.fillStyle='#39ff7a';g.beginPath();g.moveTo(90,80);g.lineTo(84,98);g.lineTo(96,98);g.closePath();g.fill();
}
// ---------- quality ----------
let qualityMode=params.get('q')||'auto',fpsEMA=60,adaptT=0;
function applyQuality(tier:string){
  if(tier==='ultra'){pixelRatio=Math.min(devicePixelRatio,1.75);reflector.visible=true;clouds.visible=true;bloom.enabled=true;renderer.shadowMap.enabled=true;sun.castShadow=true;}
  else if(tier==='high'){pixelRatio=Math.min(devicePixelRatio,1.25);reflector.visible=true;clouds.visible=true;bloom.enabled=true;sun.castShadow=true;}
  else{pixelRatio=0.85;reflector.visible=false;clouds.visible=true;bloom.enabled=false;sun.castShadow=false;}
  resize();
}
$('quality').addEventListener('change',e=>{qualityMode=(e.target as HTMLSelectElement).value;
  if(qualityMode!=='auto')applyQuality(qualityMode);});
$('tod').addEventListener('change',e=>setTOD((e.target as HTMLSelectElement).value));
// ---------- menu ----------
const jetsEl=$('jets');
JETS.forEach((j,i)=>{const b=document.createElement('button');b.className='jet'+(i===selected?' sel':'');
  b.innerHTML=`<b>${j.name}</b><small>${j.role}<br>SPD ${Math.round(j.speed*100)} · TURN ${Math.round(j.turn*100)} · ARMOR ${j.armor} · MSL ${j.msl}</small>`;
  b.addEventListener('click',()=>{selected=i;document.querySelectorAll('.jet').forEach((el,k)=>el.classList.toggle('sel',k===i));setPreview(i);});
  jetsEl.appendChild(b);});
$('start').addEventListener('click',startMission);
$('restart').addEventListener('click',startMission);
$('hangar').addEventListener('click',showMenu);
// ---------- loop ----------
const clock=new THREE.Clock();let elapsed=0;
function animate(){
  requestAnimationFrame(animate);
  const dt=Math.min(clock.getDelta(),0.05);elapsed+=dt;
  if(dt>0)fpsEMA=fpsEMA*0.95+(1/dt)*0.05;
  // particles
  for(let i=0;i<PMAX;i++){if(pLife[i]<=0)continue;pLife[i]-=dt;
    pPos[i*3]+=pVel[i*3]*dt;pPos[i*3+1]+=pVel[i*3+1]*dt;pPos[i*3+2]+=pVel[i*3+2]*dt;
    pVel[i*3+1]-=14*dt;
    if(pLife[i]<=0)pPos[i*3+1]=-9999;}
  pGeo.attributes.position.needsUpdate=true;pGeo.attributes.color.needsUpdate=true;
  for(const t of tracers)if(t.life>0){t.life-=dt;if(t.life<=0)t.line.visible=false;}
  flash.intensity=Math.max(0,flash.intensity-dt*26000);
  ocean.position.y=-2+Math.sin(elapsed*0.7)*0.5;
  ocean.material.normalMap!.offset.set(elapsed*0.05,elapsed*0.032);
  cloudUni.fogD.value=(scene.fog as THREE.FogExp2).density;
  if(state==='menu'&&preview){
    preview.rotation.y+=dt*0.35;preview.position.y=PREVIEW_POS.y+Math.sin(elapsed*0.8)*1.5;
    camera.up.set(0,1,0);
    const sway=Math.sin(elapsed*0.15)*0.22; // gentle arc on the seaward (-X) side
    camera.position.set(preview.position.x-Math.cos(sway)*30,preview.position.y+5,preview.position.z+Math.sin(sway)*30);
    menuDir.copy(preview.position).sub(camera.position).normalize();
    menuRight.crossVectors(menuDir,camera.up).normalize();
    menuAim.copy(preview.position).addScaledVector(menuRight,-8.5);
    camera.lookAt(menuAim);
    sky.position.copy(camera.position);
    sun.target.position.copy(preview.position);
    sun.position.copy(preview.position).add(tmpV.set(-3500,1400,-5200).multiplyScalar(0.35));
  }else if(state==='playing'){
    timeLeft-=dt;if(timeLeft<=0){timeLeft=0;endGame(false,'TIME UP');}
    updatePlayer(dt);updateEntities(dt,elapsed);updateHUD();
    if(player)sky.position.copy(player.position);
    if(toastT>0){toastT-=dt;if(toastT<=0)$('toast').textContent='';}
  }else if(player){sky.position.copy(player.position);}
  // adaptive quality
  adaptT+=dt;
  if(qualityMode==='auto'&&adaptT>2.5){adaptT=0;
    if(fpsEMA<42&&pixelRatio>0.7){pixelRatio=Math.max(0.7,pixelRatio-0.22);if(pixelRatio<0.95){reflector.visible=false;bloom.enabled=false;}resize();}
    else if(fpsEMA>57&&pixelRatio<Math.min(devicePixelRatio,1.6)){pixelRatio+=0.15;resize();}
  }
  $('fps').textContent=`${Math.round(fpsEMA)} FPS · ${qualityMode.toUpperCase()} · ${Math.round(triCount/1000)}K TRI`;
  composer.render();
}
(async()=>{
  try{
    await loadJets();
    $('loading').style.display='none';
    if(params.get('tod')){($('tod') as HTMLSelectElement).value=params.get('tod')!;setTOD(params.get('tod')!);}
    if(qualityMode!=='auto')applyQuality(qualityMode);
    showMenu();
    (window as any).__game={get state(){return state;},get score(){return score;},get kills(){return kills;},triCount,selected:()=>selected,start:startMission};
    if(params.get('auto')==='1')startMission();
    animate();
  }catch(err){$('loading').textContent='LOAD FAILED — '+String(err);console.error(err);}
})();
