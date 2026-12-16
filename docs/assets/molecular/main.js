// Molecular animation for the TITAN homepage hero: the spliceosome assembling
// on and splicing a pre-mRNA, then a TEAD1–YAP complex driving transcription.
//
// Adapted from the TITAN offline prototype site (its main.js). Changes made
// for this site: module paths; structure files read from the folder named by
// the canvas's data-models attribute; colours taken from palette.js so they
// match the site; and a live caption naming the stage on screen. The motion,
// geometry and timing are unchanged.
import * as T from './vendor/three.module.js';
import { fineMeshLines } from './mesh-lines.js';
import { loadRegulation } from './regulation.js';
import { REGULATORY_ENDS } from './regulatory-motion.js';
import { PALETTE } from './palette.js';
// The prototype also ran this scene elsewhere; here it only runs in the
// homepage hero, which uses the prototype's faster homepage pacing.
const isHomepage = true;
const transcriptionSpeed = isHomepage ? 1.2 : 1;
const transcriptionCycle = REGULATORY_ENDS.at(-1);
const recruitmentSeconds = REGULATORY_ENDS[3] / (2.5 * transcriptionSpeed);
const synthesisSeconds = 10 / transcriptionSpeed;
const exportSeconds = 8 / transcriptionSpeed;
const secondsPerTarget = recruitmentSeconds + synthesisSeconds + exportSeconds;

function transcriptionTime(elapsed) {
  const target = Math.floor(elapsed / secondsPerTarget);
  const seconds = elapsed % secondsPerTarget;
  let time;
  if (seconds < recruitmentSeconds) time = seconds * REGULATORY_ENDS[3] / recruitmentSeconds;
  else if (seconds < recruitmentSeconds + synthesisSeconds)
    time = REGULATORY_ENDS[3] + (seconds-recruitmentSeconds)*(REGULATORY_ENDS[4]-REGULATORY_ENDS[3])/synthesisSeconds;
  else time = REGULATORY_ENDS[4] + (seconds-recruitmentSeconds-synthesisSeconds)*(transcriptionCycle-REGULATORY_ENDS[4])/exportSeconds;
  return target*transcriptionCycle + time;
}
import { CYCLE_SECONDS, SPLICE_STAGES, spliceFrame, spliceRNA, smooth, matchSpliceComponents, spliceComponentPose, spliceTransitionDuration } from './splice-cycle-motion.js';

const canvas = document.getElementById('molecular-canvas');
// Structure files are fetched relative to the page, from the folder the
// template names on the canvas (for example "assets/molecular/models/").
const modelFolder = canvas.dataset.models;
const stageCaption = document.getElementById('molecular-stage');
let shownStage = null;
const preference = matchMedia('(prefers-reduced-motion: reduce)');
let zoom = 1;
let elapsed = 0;
const spliceRate = 3.8;
const spliceDuration = CYCLE_SECONDS / spliceRate;
const overlap = 1.15;
const regulationStart = spliceDuration - overlap;
const loopDuration = regulationStart + secondsPerTarget - overlap;
const spinRate = .60;
const transcriptionZoom = isHomepage ? 1.3 : 1;
let drag = 0;
let tilt = 0;
let pointer;
const models = new Map();
const spliceMatches = new Map();
const loading = new Map();
const errors = new Set();
const world = new T.Scene();
const assembly = new T.Group();
const spliceScene = new T.Group();
assembly.add(spliceScene);
const camera = new T.PerspectiveCamera(36, 1, .02, 24);
world.add(assembly);

function wire(color) {
  return new T.MeshBasicMaterial({color, wireframe:true, transparent:true, depthWrite:false});
}

async function readModel(code) {
  const response = await fetch(modelFolder + code + '.json');
  if (!response.ok) throw Error('Could not load ' + code);
  return response.json();
}

function geometry(part) {
  const geo = new T.BufferGeometry();
  geo.setAttribute('position',new T.Float32BufferAttribute(part.vertices.flat(),3));
  geo.setIndex(part.faces.flat());
  const triangles = geo.toNonIndexed();
  geo.dispose();
  const count = triangles.getAttribute('position').count;
  const edges = new Uint8Array(3*count);
  for (let i=0;i<count;i++) edges[3*i + i%3] = 1;
  triangles.setAttribute('edgeCoordinate',new T.BufferAttribute(edges,3));
  return triangles;
}

function spliceModel(data) {
  const group = new T.Group();
  group.scale.setScalar(1.75);
  group.position.set(0,.10,-.12);
  const snRNAColors = PALETTE.snRNA;
  const proteinColors = PALETTE.spliceProteins;
  group.userData.centers = new Map();
  Object.values(data.groups).forEach(part => {
    const identity = part.gene ?? part.description ?? '';
    const colorIndex = [...identity].reduce((sum, letter) => sum + letter.charCodeAt(0), 0) % proteinColors.length;
    const color = snRNAColors[part.rnp] ?? proteinColors[colorIndex];
    const mesh = new T.Mesh(geometry(part), fineMeshLines(wire(color)));
    mesh.userData.part = {gene:part.gene, rnp:part.rnp, centroid:part.centroid};
    if (part.rnp && !part.gene) group.userData.centers.set(part.rnp, part.centroid);
    group.add(mesh);
  });
  return group;
}

function positionSubunits(group, frame, weight, matches, outgoing, progress) {
  let visible = false;
  for (const mesh of group.children) {
    const part = mesh.userData.part;
    const transition = matches && {counterpart:matches.get(part), outgoing, progress};
    const pose = spliceComponentPose(part, frame, group.userData.centers, transition);
    mesh.visible = pose.opacity > 0;
    mesh.position.fromArray(pose.offset);
    mesh.material.opacity = weight * pose.opacity;
    visible ||= mesh.visible;
  }
  group.visible = visible;
}

const recognitionFactors = new T.Group();
spliceScene.add(recognitionFactors);
async function loadRecognition() {
  const names=['SF1','U2AF1','U2AF2'];
  const parts=await Promise.all(names.map(readModel));
  const colors = PALETTE.recognition;
  parts.forEach((part,i)=>{
    const mesh=new T.Mesh(geometry(part),fineMeshLines(wire(colors[i])));
    mesh.scale.setScalar(.32); recognitionFactors.add(mesh);
  });
}

function requestModel(code) {
  if (models.has(code) || errors.has(code)) return Promise.resolve();
  if (loading.has(code)) return loading.get(code);
  const pending=code==='regulation' ? loadRegulation(readModel,geometry) : readModel(code).then(spliceModel);
  loading.set(code,pending.then(model => {
    model.visible = false;
    (code === 'regulation' ? assembly : spliceScene).add(model);
    models.set(code,model);
  }).catch(error => {
    // A missing structure leaves its stage blank rather than stopping the
    // animation, but the failure is still reported.
    console.error('Could not load structure ' + code, error);
    errors.add(code);
  }).finally(() => loading.delete(code)));
  return loading.get(code);
}

// Keep the source viewer's RNA paths and bonds in the same frame as its spliceosome.
const strands = {};
const direction = new T.Vector3(), start = new T.Vector3(), end = new T.Vector3();
const up = new T.Vector3(0,1,0), segment = new T.Object3D();
for (const [name,count,color] of [
  ['exon5',24,PALETTE.exon5],['exon3',24,PALETTE.exon3],['intron',64,PALETTE.intron],
]) {
  const strand = new T.InstancedMesh(new T.CylinderGeometry(.005,.005,1,6),wire(color),count);
  strand.frustumCulled = false;
  strand.visible = false;
  spliceScene.add(strand);
  strands[name] = strand;
}
function drawRNA(frame, weight) {
  const paths = spliceRNA(frame);
  recognitionFactors.visible=frame.index<3;
  const sites=[paths.branchSite,paths.intron[64],paths.intron[58]];
  recognitionFactors.children.forEach((mesh,i)=>{
    const exit = i === 0
      ? (frame.index === 1 ? smooth(frame.progress / .45) : Number(frame.index > 1))
      : (frame.index === 2 ? smooth(frame.progress / .55) : 0);
    mesh.visible=exit<1;
    mesh.material.opacity = weight * (1 - exit);
    mesh.position.fromArray(sites[i]);
    const arrival = frame.index === 0 ? 1 - smooth((frame.progress-i*.035)/.35) : 0;
    mesh.position.y += [.18,-.16,-.42][i] + .38*(exit+arrival);
    mesh.position.z+=.04;
  });
  for (const [name,strand] of Object.entries(strands)) {
    strand.visible = true;
    strand.material.opacity = weight;
    const points = paths[name];
    for (let i=0;i<points.length-1;i++) {
      start.fromArray(points[i]); end.fromArray(points[i+1]); direction.subVectors(end,start);
      segment.position.copy(start).lerp(end,.5);
      segment.scale.y = Math.max(.00001,direction.length());
      segment.quaternion.setFromUnitVectors(up,direction.normalize());
      segment.updateMatrix(); strand.setMatrixAt(i,segment.matrix);
    }
    strand.instanceMatrix.needsUpdate = true;
  }
}

function renderSplicing(time, frame, weight) {
  spliceScene.visible = weight > 0;
  if (!spliceScene.visible) return;
  drawRNA(frame, weight);
  const code = frame.stage.code;
  const model = models.get(code);
  const priorCode = SPLICE_STAGES[frame.index - 1]?.code;
  const previous = priorCode === code ? null : models.get(priorCode);
  let matches = null;
  if (model && previous && frame.progress < spliceTransitionDuration) {
    if (!spliceMatches.has(frame.index)) {
      const parts = group => group.children.map(mesh => mesh.userData.part);
      spliceMatches.set(frame.index, matchSpliceComponents(parts(previous), parts(model)));
    }
    matches = spliceMatches.get(frame.index);
  }
  for (const [key, structure] of models) {
    if (key !== 'regulation') structure.visible = false;
  }
  if (model) positionSubunits(model, frame, weight, matches, false, frame.progress);
  if (matches) {
    const priorTime = time - frame.progress * frame.stage.seconds - .00001;
    positionSubunits(previous, spliceFrame(priorTime), weight, matches, true, frame.progress);
  }
}

function fadeRegulation(group, weight) {
  const altered = new Map();
  if (weight < 1) {
    group.traverseVisible(object => {
      const material = object.material;
      if (!material || altered.has(material)) return;
      altered.set(material, material.opacity);
      material.opacity *= weight;
    });
  }
  return () => {
    for (const [material, opacity] of altered) material.opacity = opacity;
  };
}
canvas.onpointerdown = event => { pointer = [event.clientX,event.clientY]; canvas.setPointerCapture(event.pointerId); };
canvas.onpointerup = canvas.onpointercancel = () => { pointer = null; };
canvas.onpointermove = event => {
  if (!pointer) return;
  drag += (event.clientX-pointer[0])*.009; tilt += (event.clientY-pointer[1])*.008;
  pointer = [event.clientX,event.clientY];
};

canvas.addEventListener('wheel', event => {
  if (!event.ctrlKey) return;
  event.preventDefault();
  zoom = Math.min(1.7, Math.max(.65, zoom * Math.exp(event.deltaY * .008)));
}, {passive:false});

// The live caption names the stage of whichever scene dominates the frame, so
// a visitor can tell what the mesh is showing. Stage names come from the
// prototype's own data: SPLICE_STAGES titles for splicing and the TEAD
// family's stage list (reg-meta.json) for transcription.
function transcriptionStage(time, regulation) {
  const seconds = ((time % transcriptionCycle) + transcriptionCycle) % transcriptionCycle;
  const index = REGULATORY_ENDS.findIndex(end => seconds < end);
  return 'Transcription · ' + (index + 1) + ' · ' + regulation.userData.stages[index];
}

function showStage(text) {
  // Only touch the page when the stage changes, not on every frame.
  if (!stageCaption || text === shownStage) return;
  shownStage = text;
  stageCaption.textContent = text;
}

function startViewer() {
  // Load later snapshots in sequence while the early assembly is playing.
  loadRecognition().catch(console.error);
  requestModel(SPLICE_STAGES[0].code).then(async () => {
    for (const code of [...new Set(SPLICE_STAGES.map(stage => stage.code))].slice(1)) {
      await requestModel(code);
    }
    await requestModel('regulation');
  });
  const renderer = new T.WebGLRenderer({canvas,alpha:true,antialias:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio,1.6));
  const resize = () => {
    const {width,height} = canvas.getBoundingClientRect();
    renderer.setSize(width,height,false);
    camera.aspect = width/height;
    camera.updateProjectionMatrix();
  };
  new ResizeObserver(resize).observe(canvas);
  resize();
  let last = performance.now();
  let onscreen = true;
  new IntersectionObserver(([entry]) => {onscreen = entry.isIntersecting;}).observe(canvas);
  renderer.setAnimationLoop(now => {
    const dt = Math.min(.35,(now-last)/1000); last=now;
    if (document.hidden || !onscreen) return;
    const phase = elapsed % loopDuration;
    let spliceWeight = 1 - smooth((phase - regulationStart) / overlap);
    if (elapsed >= loopDuration && phase < overlap) spliceWeight = smooth(phase / overlap);
    const regulation = models.get('regulation');
    const regulationWeight = (regulation ? 1 - spliceWeight : 0);
    spliceWeight = 1 - regulationWeight;

    const spliceTime = Math.min(phase, spliceDuration - .00001) * spliceRate;
    const frame = spliceFrame(spliceTime);
    renderSplicing(spliceTime, frame, spliceWeight);
    const regulationElapsed = phase >= regulationStart
      ? phase - regulationStart
      : loopDuration + phase - regulationStart;
    const regulationTime = transcriptionTime(Math.min(regulationElapsed, secondsPerTarget - .00001));
    if (regulation) {
      regulation.visible = regulationWeight > 0;
      if (regulation.visible) regulation.userData.motions[0](regulationTime);
    }
    showStage(regulationWeight > .5
      ? transcriptionStage(regulationTime, regulation)
      : 'Splicing · ' + frame.stage.title);

    const sweep = (1 - Math.cos(elapsed * .77)) * .5;
    const catalysisFraming = frame.index === 4 ? smooth(frame.progress) : Number(frame.index > 4);
    const spliceDistance = 3.65 - (1.75 - .7 * catalysisFraming) * smooth(sweep);
    const cycleTime = regulationTime % transcriptionCycle;
    const followRNA = smooth((cycleTime - 15) / 4) * (1 - smooth((cycleTime - 32) / 5));
    const regulatoryDistance = (5.4 - .65 * smooth(sweep) - 1.35 * followRNA) / (Math.min(1, camera.aspect) * transcriptionZoom);
    const distance = spliceDistance * spliceWeight + regulatoryDistance * regulationWeight;
    camera.position.set(0, 0, distance * (canvas.clientWidth < 700 ? 1.15 : 1) * zoom);
    // A single angle drives both scenes and continues across every stage and loop.
    assembly.rotation.set(.10 + tilt, elapsed * spinRate + drag, -.055);
    assembly.position.set(0, .04 - .11 * catalysisFraming * spliceWeight, 0);
    const restore = regulation?.visible ? fadeRegulation(regulation, regulationWeight) : null;
    renderer.render(world, camera);
    restore?.();
    if (models.size && !canvas.hasAttribute('data-rendered')) canvas.setAttribute('data-rendered', '');
    if (!preference.matches && models.has(SPLICE_STAGES[0].code)) elapsed += dt;
  });
}
try { startViewer(); } catch(error) {
  console.error(error);
}
