import {record,evidenceColor,actorGenes,selectTargets,targetCandidates} from './regulatory-selection.js';
export const REGULATORY_ENDS=[4,8,12,17,25,37];
export function regulatoryFrame(t){const seconds=((t%37)+37)%37;const index=REGULATORY_ENDS.findIndex(x=>seconds<x),start=index?REGULATORY_ENDS[index-1]:0;return {index,progress:(seconds-start)/(REGULATORY_ENDS[index]-start),seconds}}
const ease=x=>{x=Math.max(0,Math.min(1,x));return x*x*(3-2*x)};
export function buildRegulatoryScene(T,scene,arm,key,factor,meta,pack,models,api,display={}){
 const candidates = targetCandidates(meta,pack,key,factor);
 const targets = display.target ? candidates.filter(row=>row.gene===display.target) : selectTargets(candidates);
 if (display.target && targets.length!==1) throw Error('Missing target in regulatory network: '+display.target);
 const actors = display.actors ?? actorGenes(meta,pack,key,factor);
 const roots=new Map(),m=meta.families[key],runtime={key,factor,actors,targets:targets.map(x=>x.gene),phase:0,kinetics:'matched illustrative sequence',source_rows:pack.rows.length};scene.userData.regulatory=runtime;
 const mat=(color,opacity=.38)=>new T.MeshStandardMaterial({color,roughness:.6,transparent:true,opacity,depthWrite:false,side:T.DoubleSide,forceSinglePass:true});
 const mesh=(geometry,color,parent=scene,opacity=.38)=>{const o=new T.Mesh(geometry,mat(color,opacity));o.userData.noWireOverlay=true;parent.add(o);return o};
 function tag(root,name,sub,id,offset=.16){root.userData.noGlyphMagnification=true;const el=api.label(scene,root,name,sub,()=>api.select(id),offset);el.classList.add('reg-label');el.dataset.regEntity=id;return el}
 function protein(g,p,scale=.42,modelName=g){
  const root=new T.Group(),r=record(meta,pack,'rna',g);scene.add(root);root.position.fromArray(p);root.scale.setScalar(scale);const o=mesh(api.geometry(modelName),evidenceColor(r,arm),root);root.userData.regEntity=g;root.userData.noGlyphMagnification=true;api.clickable(scene,o,()=>api.select(g));
  const tf=record(meta,pack,'grn_tf',g);if(tf&&arm){o.material.emissive.setHex(evidenceColor(tf,arm));o.material.emissiveIntensity=.22;o.userData.tfRim=true;const rim=new T.Mesh(o.geometry,new T.MeshBasicMaterial({color:evidenceColor(tf,arm),transparent:true,opacity:.12,side:T.BackSide,depthWrite:false}));rim.scale.setScalar(1.045);root.add(rim)}
  const sub=tf?'TF '+(arm?tf.log2fc.toFixed(2):'reference'):r?'RNA '+(arm?r.log2fc.toFixed(2):'reference'):'Evidence unavailable';tag(root,modelName==='NICD'?'NICD · NOTCH1':g==='WWTR1'?'TAZ · WWTR1':g,sub,g);roots.set(g,root);return root;
 }
 // The envelope opens toward the nuclear DNA on the right, with a gap for transport.
 const curveGeo=(pts,r=.009)=>{const geo=new T.TubeGeometry(new T.CatmullRomCurve3(pts.map(p=>new T.Vector3(...p))),32,r,6,false);geo.userData.regTransient=true;return geo};
 for(const x of [-.22,-.16])for(const side of [-1,1]){
  const points=Array.from({length:12},(_,i)=>{const y=side*(.20+i/11*1.12);return [x+.12*y*y,y,.0]});const o=mesh(curveGeo(points),0x91b6c2,scene,.16);o.userData.disposableGeometry=true;
 }
 for(const [name,p]of [['Cytoplasm',[-1,.98,0]],['Nuclear envelope',[-.21,.95,0]],['Nucleoplasm',[.90,.95,0]]]){const a=new T.Object3D();a.position.fromArray(p);scene.add(a);const el=api.label(scene,a,name,'',()=>{},0);el.classList.add('reg-zone');el.dataset.erPriority='true'}
 const up=new T.Vector3(0,1,0),dummy=new T.Object3D(),pa=new T.Vector3(),pb=new T.Vector3(),delta=new T.Vector3();
 function segments(n,color,r){const o=new T.InstancedMesh(api.unitBond,mat(color,.55),n);o.instanceMatrix.setUsage(T.DynamicDrawUsage);o.frustumCulled=false;scene.add(o);return {o,put(i,a,b){pa.fromArray(a);pb.fromArray(b);delta.subVectors(pb,pa);dummy.position.copy(pa).add(pb).multiplyScalar(.5);dummy.quaternion.setFromUnitVectors(up,delta.normalize());dummy.scale.set(r,Math.max(.0001,pa.distanceTo(pb)),r);dummy.updateMatrix();o.setMatrixAt(i,dummy.matrix)},done(){o.instanceMatrix.needsUpdate=true}}}
 const lanes=targets.map((target,i)=>{
  const backboneRadius=display.dnaBackboneRadius??.0045;
  const y=(targets.length-1)*.285-i*.57,center=new T.Vector3(.67,y,.02),strands=[segments(47,0x91bfdb,backboneRadius),segments(47,0xc5b0dd,backboneRadius)],rungs=segments(24,0xc7cbad,.0035),rna=segments(64,evidenceColor(target.rna,arm),.0075);
  for(const strand of strands) strand.o.userData.dnaBackbone=true;
  rna.o.userData.transcript=true;
  const anchor=new T.Object3D();anchor.position.set(1.29,y,.08);scene.add(anchor);tag(anchor,target.gene,target.rna?'RNA '+(arm?target.rna.log2fc.toFixed(2):'reference'):'RNA unavailable',target.gene,.12);
  const dnapt=(j,side,open,polymeraseX)=>{const x=.12+j/47*1.12,theta=j*.55+side*Math.PI,bubble=Math.exp(-(((x-polymeraseX)/.15)**2))*open;return [x,y+.065*Math.cos(theta)*(1+1.3*bubble),.02+.065*Math.sin(theta)]};
  function drawDNA(open,polymeraseX=.55){for(let side=0;side<2;side++){for(let j=0;j<47;j++)strands[side].put(j,dnapt(j,side,open,polymeraseX),dnapt(j+1,side,open,polymeraseX));strands[side].done()}for(let j=0;j<24;j++)rungs.put(j,dnapt(j*2,0,open,polymeraseX),dnapt(j*2,1,open,polymeraseX));rungs.done()}
  drawDNA(0);rna.o.visible=false;const exportPath=new T.CatmullRomCurve3([new T.Vector3(1.04,y+.065,.15),new T.Vector3(.12,y*.5,.15),new T.Vector3(-.19,0,.15),new T.Vector3(-.85,.12,.08)]);return {target,center,y,rna,strands,rungs,drawDNA,anchor,exportPath};
 });
 const polymerase=api.structure(scene,'9EHZ',.12);polymerase.userData.noGlyphMagnification=true;polymerase.traverse(o=>{if(o.isLineSegments)o.visible=false;if(o.isMesh){o.userData.noWireOverlay=true;o.material.opacity=.20}});polymerase.visible=false;
 // DNA is schematic; source monomers retain their full surfaces. Assemblies and
 // contact positions are illustrative and never described as molecular docking.
 const primary=protein(factor,key==='ar'?[-1,.25,.05]:[.48,.75,.09],.48);
 let migrators=[];
 for(const [i,g]of actors.filter(g=>g!==factor).entries()){
  const nuclear=['EP300','NCOA1','MAML1'].includes(g)||g.startsWith('JUN')||g.startsWith('FOS');
  const p=nuclear?[.30+(i%3)*.40,-.90+(i%2)*.16,-.10]:[-1.20+(i%2)*.45,.55-Math.floor(i/2)*.4,.02];protein(g,p,g==='EP300'?.42:.38);
 }
 if(key==='tead')migrators=['YAP1','WWTR1'].filter(g=>roots.has(g));
 else if(key==='ar')migrators=['AR'];
 else if(key==='ap1')migrators=actors.filter(g=>g==='YAP1'||g==='WWTR1');
 else if(key==='notch'){
  const receptor=roots.get('NOTCH1');receptor.position.set(-1.15,.20,0);receptor.scale.setScalar(.64);roots.get('JAG1').position.set(-1.38,.67,.05);roots.get('ADAM10').position.set(-1.35,-.15,0);roots.get('PSEN1').position.set(-1.13,-.48,0);
  for(const x of [-1.27,-1.21]){const o=mesh(curveGeo([[x,-.75,-.1],[x+.03,0,0],[x,.90,.02]]),0xb6c5ad,scene,.18);o.userData.disposableGeometry=true}
  const anchor=new T.Object3D();anchor.position.set(-1.5,.98,0);scene.add(anchor);const label=api.label(scene,anchor,'Plasma membrane','JAG1 on adjacent cell',()=>{},.03);label.classList.add('reg-zone');
  const remainder=mesh(api.geometry('NOTCH_remainder'),evidenceColor(record(meta,pack,'rna','NOTCH1'),arm),receptor);remainder.visible=false;receptor.userData.remainder=remainder;
  const nicd=protein('NOTCH1',[-1.05,.18,.03],.64,'NICD');roots.set('NICD',nicd);roots.set('NOTCH1',receptor);nicd.children[0].position.fromArray(models.NOTCH1.NICD.center).negate();nicd.visible=false;migrators=['NICD'];
 }
 if(key==='tead'){roots.get('YWHAB').position.set(-1.04,.07,.07);roots.get('LATS1').position.set(-1.35,.32,0);}
 if(key==='ar'){roots.get('HSP90AA1').position.set(-1.08,.27,.04);roots.get('FKBP4').position.set(-.87,.04,.06);}
 let androgen=null,arPartner=null;
 if(key==='ar'){
  arPartner=protein('AR',[.92,-.52,.05],.42);roots.set('AR_partner',arPartner);roots.set('AR',primary);
  const ligand=models.DHT,root=new T.Group();root.userData.regEntity='DHT';root.userData.noGlyphMagnification=true;scene.add(root);root.scale.setScalar(.25);
  const atomGeo=api.unitAtom,bondGeo=api.unitBond,work=new T.Object3D(),axis=new T.Vector3(0,1,0);
  for(const element of ['C','O','H']){const records=ligand.atoms.filter(a=>a.element===element),o=new T.InstancedMesh(atomGeo,mat(element==='O'?0xefaa79:element==='H'?0xc8d4d7:0xc9b784,.65),records.length);records.forEach((a,i)=>{work.position.fromArray(a.position);work.quaternion.identity();work.scale.setScalar(element==='H'?.027:.048);work.updateMatrix();o.setMatrixAt(i,work.matrix)});root.add(o);api.clickable(scene,o,()=>api.select('DHT'))}
  const bonds=new T.InstancedMesh(bondGeo,mat(0xc9b784,.60),ligand.bonds.length);ligand.bonds.forEach((b,i)=>{const a=new T.Vector3(...ligand.atoms[b.a].position),c=new T.Vector3(...ligand.atoms[b.b].position),v=c.clone().sub(a);work.position.copy(a).add(c).multiplyScalar(.5);work.quaternion.setFromUnitVectors(axis,v.clone().normalize());work.scale.set(.018,v.length(),.018);work.updateMatrix();bonds.setMatrixAt(i,work.matrix)});root.add(bonds);tag(root,'DHT','Ligand context · not measured','DHT',.11);androgen=root;
 }
 const home=new Map([...roots].map(([g,r])=>[g,r.position.clone()]));
 for(const g of migrators){const r=roots.get(g);if(g!=='NICD'){r.position.set(-.85+(g==='WWTR1'?.25:0),.25+(g==='WWTR1'?-.35:0),.05);home.set(g,r.position.clone())}}
 const apPartners=key==='ap1'?actors.filter(g=>g!==factor&&(g.startsWith('JUN')||g.startsWith('FOS'))):[];
 const kinaseRoutes=new Map();if(key==='ap1')for(const g of ['MAPK8','MAPK1'])kinaseRoutes.set(g,new T.CatmullRomCurve3([home.get(g).clone(),new T.Vector3(-.19,0,.1),new T.Vector3(.12,.35,.1),new T.Vector3(g==='MAPK8'?.42:.88,.62,.12)]));
 const migrationRoutes=new Map();for(const [i,l]of lanes.entries())for(const [j,g]of migrators.entries()){const destination=l.center.clone().add(new T.Vector3(-.15+j*.19,.14+j*.08,.15+j*.04));migrationRoutes.set(i+'|'+g,new T.CatmullRomCurve3([home.get(g).clone(),new T.Vector3(-.45,0,.10),new T.Vector3(-.19,0,.12),new T.Vector3(.07,.04,.14),destination]));}
 const feedback=roots.get('NRARP');if(feedback)feedback.visible=false;
 const feedbackRoutes=new Map();if(feedback)lanes.forEach((l,i)=>feedbackRoutes.set(i,new T.CatmullRomCurve3([new T.Vector3(-.84,.14,.13),new T.Vector3(-.19,0,.13),l.center.clone().add(new T.Vector3(.03,.22,.17))])));
 const phaseAnchor=new T.Object3D();phaseAnchor.position.set(.42,.91,.1);scene.add(phaseAnchor);const phaseLabel=api.label(scene,phaseAnchor,'Sequence','',()=>api.evidence(),0);phaseLabel.classList.add('reg-phase');phaseLabel.dataset.erPriority='flow';
 let epoch=null,lastStage=-1,lastLane=-1;
 scene.userData.motions.push(t=>{
  if(epoch===null)epoch=t;const elapsed=t-epoch,f=regulatoryFrame(elapsed),laneIndex=lanes.length?Math.floor(elapsed/37)%lanes.length:0,lane=lanes[laneIndex],destination=lane?lane.center.clone().add(new T.Vector3(-.15,.14,.15)):new T.Vector3(.55,.3,.12);runtime.phase=f.index;runtime.target=lane?.target.gene||null;
  if(f.index!==lastStage||laneIndex!==lastLane){phaseLabel.firstChild.textContent=(f.index+1)+' / 6 · '+m.stages[f.index];const sm=phaseLabel.querySelector('small');if(sm)sm.textContent=lane?(f.index>=4?lane.target.gene+(lane.target.rna?' · target RNA':' · preferred RNA unavailable'):'Literature sequence · timing illustrative'):'No target edge indexed';lastStage=f.index;lastLane=laneIndex}
  const entering=key==='notch'?ease((f.seconds-8)/4):ease((f.seconds-4)/8),returning=ease((f.seconds-34)/3),arrival=entering*(1-returning);
  migrators.forEach((g,i)=>{const r=roots.get(g),start=home.get(g);const end=destination.clone().add(new T.Vector3(i*.19,i*.08,.04*i));const route=migrationRoutes.get(laneIndex+'|'+g);if(route)route.getPoint(arrival,r.position);else r.position.lerpVectors(start,end,arrival);if(g==='NICD')r.visible=f.seconds>=8&&f.seconds<36.9});
  if(key==='notch'){const r=roots.get('NOTCH1');r.children[0].visible=f.seconds<8||f.seconds>=36.9;r.userData.remainder.visible=!r.children[0].visible;}
  if(!migrators.includes(factor))primary.position.lerpVectors(home.get(factor),destination,ease((f.seconds-12)/5)*(1-returning));
  for(const g of m.cofactors.filter(g=>roots.has(g))){if(migrators.includes(g))continue;const r=roots.get(g);r.position.lerpVectors(home.get(g),destination.clone().add(new T.Vector3(.14,-.18,-.03)),ease((f.seconds-12)/5)*(1-returning));}
  if(key==='notch'){const r=roots.get('MAML1');r.position.lerpVectors(home.get('MAML1'),destination.clone().add(new T.Vector3(.20,.08,0)),ease((f.seconds-12)/5)*(1-returning));}
  if(key==='tead' && display.target){
   // YAP meets TEAD first, then travels with the factor to the regulatory DNA.
   // These offsets illustrate contact between the structural envelopes.
   const yap=roots.get('YAP1'),p300=roots.get('EP300');
   const bind=ease((f.seconds-7)/5)*(1-returning);
   yap.position.lerp(primary.position.clone().add(new T.Vector3(-.28,.09,.02)),bind);
   const recruit=ease((f.seconds-12.7)/4.3)*(1-returning);
   p300.position.lerpVectors(home.get('EP300'),primary.position.clone().add(new T.Vector3(.12,-.23,-.03)),recruit);
  }
  if(key==='tead'){
   const released=ease((f.seconds-3)/3)*(1-returning),lats=roots.get('LATS1'),adapter=roots.get('YWHAB');
   lats.position.copy(home.get('LATS1')).add(new T.Vector3(.18*Math.sin(Math.min(1,f.seconds/4)*Math.PI)*(1-returning),0,0));
   adapter.position.copy(home.get('YWHAB')).add(new T.Vector3(-.17*released,-.16*released,0));
  }
  if(key==='ap1'){
   for(const [g,path]of kinaseRoutes){const engagement=ease(f.seconds/4)*(1-ease((f.seconds-8)/4));path.getPoint(engagement,roots.get(g).position);}
   apPartners.forEach((g,i)=>roots.get(g).position.lerpVectors(home.get(g),destination.clone().add(new T.Vector3(.13+i*.12,.06,.02)),ease((f.seconds-8)/9)*(1-returning)));
  }
  if(key==='notch'){
   const adam=roots.get('ADAM10'),psen=roots.get('PSEN1');
   adam.position.copy(home.get('ADAM10')).add(new T.Vector3(.1,.16,0).multiplyScalar(Math.sin(Math.PI*Math.max(0,Math.min(1,(f.seconds-3)/3)))));
   psen.position.copy(home.get('PSEN1')).add(new T.Vector3(0,.2,0).multiplyScalar(Math.sin(Math.PI*Math.max(0,Math.min(1,(f.seconds-5)/3)))));
  }
  if(androgen){const bound=ease((f.seconds-1)/4);androgen.position.lerpVectors(new T.Vector3(-1.20,.65,.08),primary.position.clone().add(new T.Vector3(.10,.02,.12)),bound);androgen.visible=f.seconds<34;arPartner.position.lerpVectors(home.get('AR_partner'),destination.clone().add(new T.Vector3(.15,.05,.03)),ease((f.seconds-12)/5)*(1-returning));}
  if(feedback){feedback.visible=lane?.target.gene==='NRARP'&&f.seconds>=29;feedbackRoutes.get(laneIndex)?.getPoint(ease((f.seconds-29)/5),feedback.position);feedback.scale.setScalar(.27);if(feedback.visible&&f.seconds>33){const nicd=roots.get('NICD');nicd.position.add(new T.Vector3(0,-.18,0).multiplyScalar(ease((f.seconds-33)/4)));}}
  if(key==='ar'){for(const [i,g]of ['HSP90AA1','FKBP4'].entries()){const r=roots.get(g);r.position.lerpVectors(home.get(g),home.get(g).clone().add(new T.Vector3(-.18,-.12,0)),ease((f.seconds-4)/4)*(1-returning));}}
  polymerase.visible=!!lane&&f.index===4;
  const elongation = f.index===4 ? f.progress : 1;
  const polymeraseX = .34 + .7*elongation;
  if(lane) polymerase.position.set(polymeraseX,lane.y+.02,.02);
  lanes.forEach((l,i)=>{
   const active = i===laneIndex && f.index>=4;
   l.drawDNA(active && f.index===4 ? Math.sin(Math.PI*f.progress) : 0,polymeraseX);
   const dnaOpacity = f.index >= 4 && i !== laneIndex ? .20 : .48;
   for (const strand of l.strands) strand.o.material.opacity=dnaOpacity;
   l.rungs.o.material.opacity=dnaOpacity*.7;
   l.rna.o.visible=active;
   if(!active) return;

   // The growing end stays at Pol II until release. The free strand extends
   // behind the moving polymerase and keeps its full length during export.
   const origin = f.index===4 ? new T.Vector3(polymeraseX,l.y+.065,.15)
     : l.exportPath.getPoint(ease(f.progress));
   const extent = 64*elongation;
   const count = Math.ceil(extent);
   l.rna.o.count=count;
   function point(k) {
     const u=Math.min(k,extent)/64;
     return [origin.x-.85*u+.085*Math.sin(13*u),
       origin.y+.48*u+.13*Math.sin(10*u),
       origin.z+.33*u+.1*Math.sin(14*u)];
   }
   for(let j=0;j<count;j++) l.rna.put(j,point(j),point(j+1));
   l.rna.done();
  });
 });
 return runtime;
}
