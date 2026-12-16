// Transcription scene for the homepage animation: TEAD1 with YAP, EP300,
// 14-3-3 (YWHAB) and LATS1 recruiting RNA polymerase to the CFL1 target gene.
//
// Adapted from the TITAN offline prototype site (its regulation.js). Changes
// for this site: module paths, colours taken from palette.js, and the TEAD
// stage names stored on the returned group for main.js's live caption. The
// evidence pack it reads is the reduced copy written by
// tools/prune_regulatory_pack.py.
import * as T from './vendor/three.module.js';
import {fineMeshLines} from './mesh-lines.js';
import {buildRegulatoryScene} from './regulatory-motion.js';
import {analysisPack} from './regulatory-selection.js';
import {PALETTE} from './palette.js';

export async function loadRegulation(read, geometry) {
  const [meta, source, polymerase] = await Promise.all(['reg-meta','reg-pack','9EHZ'].map(read));
  const pack = analysisPack(meta,source,'pseudobulk');
  const proteins = ['TEAD1','YAP1','EP300','YWHAB','LATS1'];
  const shapes = new Map(await Promise.all(proteins.map(async gene => [gene,geometry(await read(gene))])));
  const group = new T.Group();
  group.userData.motions = [];
  group.userData.stages = meta.families.tead.stages;
  const api = {
    unitBond:new T.CylinderGeometry(1,1,1,6),
    geometry:gene=>shapes.get(gene),
    label() {const label=document.createElement('span'); label.append(' ',document.createElement('small')); return label;},
    clickable() {},
    structure(parent,id,scale) {
      const object = new T.Group();
      for(const part of Object.values(polymerase.groups)) object.add(new T.Mesh(geometry(part),new T.MeshBasicMaterial({color:PALETTE.polymerase})));
      object.scale.setScalar(scale*2);
      parent.add(object);
      return object;
    }
  };
  buildRegulatoryScene(T,group,false,'tead','TEAD1',meta,pack,{},api,{
    target:'CFL1', actors:proteins, dnaBackboneRadius:.012,
  });
  const proteinColors = PALETTE.regulatoryProteins;
  const nucleotideMaterials = [];
  group.traverse(obj=>{
    if (!obj.isMesh) return;
    const source = obj.material;
    // Proteins take their named colour; everything else (envelope, DNA,
    // transcript) swaps the prototype's colour for its palette equivalent.
    const color = proteinColors[obj.parent.userData.regEntity]
      ?? PALETTE.regulatorySurroundings.get(source.color.getHex())
      ?? source.color;
    const material = new T.MeshBasicMaterial({
      color,
      transparent:true,
      depthWrite:false,
      wireframe:!obj.isInstancedMesh || obj.userData.dnaBackbone === true,
      opacity:obj.userData.disposableGeometry ? source.opacity : 1,
    });
    obj.material = material;
    source.dispose();
    if (obj.geometry.hasAttribute('edgeCoordinate')) fineMeshLines(material);
    if (obj.isInstancedMesh) nucleotideMaterials.push(material);
  });
  const animate = group.userData.motions[0];
  group.userData.motions[0] = time => {
    animate(time);
    // In the homepage's single-target scene all the nucleotide strokes are opaque.
    for (const material of nucleotideMaterials) {
      material.opacity = 1;
    }
  };
  group.userData.motions[0](0);
  return group;
}
