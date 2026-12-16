// Authored temporal states, not kinetic estimates from differential expression.
export const SPLICE_STAGES=[
 {key:'recognition',title:'1 · Site recognition',code:'6QX9',seconds:8,detail:'U1 recognizes the 5′ splice site. SF1 binds the branch region; U2AF2 recognizes the polypyrimidine tract and U2AF1 the 3′ AG. RBP binding sites are illustrative.'},
 {key:'a',title:'2 · U2 recruitment',code:'6QX9',seconds:7,detail:'U2 engages the branch site, replacing SF1. U1 and U2 are shown as separated subassemblies from the pre-B structure; this is an authored early arrangement, not a solved A complex.'},
 {key:'preb',title:'3 · Tri-snRNP arrival',code:'6QX9',seconds:7,detail:'The U4/U6·U5 tri-snRNP joins U1 and U2 to form pre-B. The intact human pre-B snapshot provides the resolved assembly.'},
 {key:'b',title:'4 · U1 release',code:'6AHD',seconds:7,detail:'DDX23/PRP28 mediates transfer of the 5′ splice site from U1 to U6. U1 leaves; U5 anchors the upstream exon in the B complex.'},
 {key:'bact',title:'5 · Activation',code:'5Z56',seconds:8,detail:'SNRNP200/BRR2 unwinds U4/U6. U4 departs and the U2/U6 catalytic RNA network forms. Further remodeling precedes branching; the displayed snapshot is Bact.'},
 {key:'c',title:'6 · Intron branching',code:'5YZG',seconds:10,detail:'The intron arches upward as the splice junctions approach. Branch-point A attacks the 5′ splice site to close the lariat loop and free the upstream exon. The 3′ tail remains attached to the downstream exon.'},
 {key:'p',title:'7 · Exon ligation',code:'6ICZ',seconds:10,detail:'The 3′ splice site docks next to the free end of the upstream exon. The exons join as the intron is cut free. The excised lariat retains its 3′ tail.'},
 {key:'ils',title:'8 · Transcript release',code:'6ID1',seconds:8,detail:'DHX8/PRP22 releases the spliced transcript. The intron-lariat spliceosome retains the intron; the ILS2 snapshot contains DHX15/PRP43 for disassembly.'},
 {key:'reset',title:'9 · Disassembly',code:'6ID1',seconds:7,detail:'DHX15/PRP43-associated disassembly releases the lariat and recycling components. The lariat retains its tail; debranching is a separate later process and is not shown. A new generic pre-mRNA begins the next loop.'}
];
export const CYCLE_SECONDS=SPLICE_STAGES.reduce((s,x)=>s+x.seconds,0);
export const clamp=x=>Math.max(0,Math.min(1,x));
export const smooth=x=>{const t=clamp(x);return t*t*(3-2*t)};
const mix = (a, b, t) => a.map((value, axis) => value + (b[axis] - value) * t);
const spliceReactionEnd = .55;

export function spliceFrame(time, selected = null) {
  let elapsed = ((time % CYCLE_SECONDS) + CYCLE_SECONDS) % CYCLE_SECONDS;
  let index = 0;
  if (selected !== null) {
    index = Math.max(0, SPLICE_STAGES.findIndex(stage => stage.key === selected));
    elapsed = SPLICE_STAGES[index].seconds * (selected === 'p' ? .8 : .7);
  } else {
    while (elapsed >= SPLICE_STAGES[index].seconds) {
      elapsed -= SPLICE_STAGES[index].seconds;
      index++;
    }
  }
  const progress = elapsed / SPLICE_STAGES[index].seconds;
  return {
    index, progress, stage: SPLICE_STAGES[index],
    branch: index < 5 ? 0 : index === 5 ? smooth(progress / spliceReactionEnd) : 1,
    ligation: index < 6 ? 0 : index === 6 ? smooth(progress / spliceReactionEnd) : 1,
    release: index < 7 ? 0 : index === 7 ? smooth(progress / .75) : 1,
    disassembly: index === 8 ? smooth(progress / .75) : 0,
    reset: index === 8 ? smooth((progress - .75) / .25) : 0,
  };
}

export function spliceRNA(frame) {
  const { index, progress, branch, ligation, release, disassembly } = frame;
  const intronSegments = 64;
  const exonSegments = 24;
  const branchIndex = 49;
  const branched = branch >= 1;
  const joined = ligation >= 1;
  const closure = [0, .08, .49];
  const junction = [0, -.10, .54];

  // The acceptor approaches while the intron folds. It docks in step two,
  // carrying the downstream exon until their splice junction is exchanged.
  const acceptor = mix([.17, -.09, .48], junction, ligation);
  const separation = index === 5 ? smooth((progress - spliceReactionEnd) / .3) : Number(index > 5);
  const lariatDeparture = index === 6 ? smooth((progress - spliceReactionEnd) / (1 - spliceReactionEnd)) : Number(index > 6);
  const intronOffset = [.28 * lariatDeparture + .48 * disassembly, .35 * lariatDeparture - .12 * disassembly, -.10 * lariatDeparture];
  function initialIntronPoint(i) {
    const f = i / intronSegments;
    return [-.42 + .84 * f, .10 * Math.sin(Math.PI * f), .39 + .06 * Math.sin(2 * Math.PI * f)];
  }

  const initialBranch = initialIntronPoint(branchIndex);
  const initialAcceptor = initialIntronPoint(intronSegments);
  const halfSpan = (initialBranch[0] - initialIntronPoint(0)[0]) / 2;
  const loopProgress = branch ** .6;
  const halfAngle = Math.PI * loopProgress;
  const radius = halfAngle === 0 ? 0 : halfSpan / halfAngle + (.32 - halfSpan / Math.PI) * loopProgress ** 2;
  const centerX = (initialBranch[0] - halfSpan) * (1 - branch) + closure[0] * branch;

  function loopPoint(i) {
    if (branch === 0) return initialIntronPoint(i);
    if (branched && (i === 0 || i === branchIndex)) return closure;

    const f = i / branchIndex;
    const angle = halfAngle * (2 * f - 1);
    const initial = initialIntronPoint(i);
    // Lift the intron in one plane. Keep the splice junctions low while
    // tapering the base and leaning the upper loop toward the branch site.
    const rise = 2 * radius * Math.sin(halfAngle * f) * Math.sin(halfAngle * (1 - f));
    const taper = 1 + branch * (.22 * rise - .14);
    const lean = .27 * branch * rise;
    return [
      centerX + radius * Math.sin(angle) * taper + lean,
      initial[1] * (1 - branch) + closure[1] * branch + rise,
      initial[2] * (1 - branch) + closure[2] * branch,
    ];
  }

  const branchPoint = loopPoint(branchIndex);
  const tailTip = mix(initialAcceptor, acceptor, branch);
  const intron = Array.from({ length: intronSegments + 1 }, (_, i) => {
    if (i <= branchIndex) {
      return loopPoint(i).map((value, axis) => value + intronOffset[axis]);
    }
    const f = (i - branchIndex) / (intronSegments - branchIndex);
    const initial = initialIntronPoint(i);
    const tail = mix(branchPoint, tailTip, f);
    const baseline = mix(initialBranch, initialAcceptor, f);
    // Follow the moving branch point at one end and the 3′ site at the other.
    tail[0] += branch * .077 * Math.sin(Math.PI * f);
    tail[2] += branch * .040 * Math.sin(Math.PI * f);
    return tail.map((value, axis) => value + (initial[axis] - baseline[axis]) * (1 - branch) + intronOffset[axis]);
  });

  const freeDonor = mix(closure, [-.07, -.10, .54], separation);
  const upstreamTip = branched ? mix(freeDonor, junction, ligation) : intron[0];
  const downstreamTip = joined ? junction : intron[intronSegments];
  const transcriptOffset = [.70 * release, .50 * release, 0];

  function exonPath(tip, upstream) {
    const direction = upstream ? -1 : 1;
    const outer = [direction * 1.35, 0, .39];
    return Array.from({ length: exonSegments + 1 }, (_, i) => {
      const fraction = (upstream ? exonSegments - i : i) / exonSegments;
      const point = mix(tip, outer, fraction);
      point[1] += direction * .025 * Math.sin(fraction * 3 * Math.PI);
      return point.map((value, axis) => value + transcriptOffset[axis]);
    });
  }

  const exon5 = exonPath(upstreamTip, true);
  const exon3 = exonPath(downstreamTip, false);
  return {
    intron, exon5, exon3, branchIndex, branchSite: intron[branchIndex],
    branched, joined, upstreamAttached: !branched, downstreamAttached: !joined,
    tailResidues: intronSegments - branchIndex,
  };
}
// Pair only unambiguous identities in neighboring deposited structures. A
// duplicated protein is identifiable by its snRNP only when that copy is unique.
function componentKey(part) {
  return part.gene ? 'protein:' + part.gene : part.rnp ? 'snRNA:' + part.rnp : null;
}

export function matchSpliceComponents(previous, current) {
  const groupByIdentity = parts => {
    const groups = new Map();
    for (const part of parts) {
      const key = componentKey(part);
      if (!key) continue;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(part);
    }
    return groups;
  };
  const matches = new Map();
  const next = groupByIdentity(current);
  for (const [identity, before] of groupByIdentity(previous)) {
    const after = next.get(identity);
    if (!after) continue;
    const pair = (from, to) => {
      matches.set(from, to);
      matches.set(to, from);
    };
    if (before.length === 1 && after.length === 1) {
      const [from] = before, [to] = after;
      if (!from.rnp || !to.rnp || from.rnp === to.rnp) pair(from, to);
      continue;
    }
    for (const from of before) {
      if (!from.rnp || before.filter(part => part.rnp === from.rnp).length !== 1) continue;
      const sameSubunit = after.filter(part => part.rnp === from.rnp);
      if (sameSubunit.length === 1) pair(from, sameSubunit[0]);
    }
  }
  return matches;
}

export const spliceTransitionDuration = .68;
const assemblyOffset = [0, .10, -.12];
const assemblyScale = 1.75;
const componentLane = {
  U1: [-.72, .28, .28],
  U2: [-.18, .65, .26],
  U4: [.70, .32, .22],
  U5: [.50, -.28, .22],
  U6: [.28, .42, -.34],
};

function radialTravel(centroid, distance) {
  const magnitude = Math.hypot(...centroid);
  return magnitude > 1e-6 ? centroid.map(coordinate => coordinate * distance / magnitude) : [0, distance, 0];
}

export function spliceComponentPose(part, frame, centers, transition) {
  const u1 = part.rnp === 'U1', u2 = part.rnp === 'U2';
  if (frame.index < 2 && !(u1 || (frame.index === 1 && u2))) {
    return { offset: [0, 0, 0], opacity: 0 };
  }

  let position = [0, 0, 0];
  let opacity = 1;
  if (frame.index <= 2 && (u1 || u2)) {
    const target = u1 ? [-.42, 0, .39] : [.24, .07, .39];
    const center = centers.get(part.rnp) ?? [0, 0, 0];
    const dock = frame.index === 2 ? 1 - smooth(frame.progress / .65) : 1;
    position = target.map((value, axis) => ((value - assemblyOffset[axis]) / assemblyScale - center[axis]) * dock);
    if ((frame.index === 0 && u1) || (frame.index === 1 && u2)) {
      opacity = smooth(frame.progress / .35);
      const remaining = 1 - smooth(frame.progress / .66);
      position = position.map((value, axis) => value + componentLane[part.rnp][axis] * remaining);
    }
  } else if (frame.index === 2) {
    position[1] = .8 * (1 - smooth(frame.progress / .65));
    opacity = smooth(frame.progress / .38);
  }

  if (transition) {
    const { counterpart, outgoing, progress } = transition;
    const entry = smooth(progress / spliceTransitionDuration);
    if (counterpart) {
      // Place both meshes at the same moving centroid during the crossfade.
      const towardOther = outgoing ? entry : 1 - entry;
      position = part.centroid.map((value, axis) => (counterpart.centroid[axis] - value) * towardOther);
      opacity *= outgoing ? 1 - entry : entry;
    } else {
      const lane = componentLane[part.rnp] ?? radialTravel(part.centroid, .51);
      const travel = outgoing ? entry : 1 - entry;
      if (componentKey(part)) position = lane.map(value => value * travel);
      opacity *= outgoing ? 1 - smooth((progress - .16) / (spliceTransitionDuration - .16)) : smooth(progress / .43);
    }
  }

  const drift = radialTravel(part.centroid, .85 * frame.disassembly);
  return {
    offset: position.map((value, axis) => value + drift[axis]),
    opacity: opacity * (1 - .92 * frame.disassembly),
  };
}

export const RBP_BINDING={
 ESRP1:{site:'intron',fraction:.17,motif:'UGG-rich',role:'Epithelial splicing regulator; downstream intronic binding can promote upstream exon inclusion.',source:'https://pmc.ncbi.nlm.nih.gov/articles/PMC4959312/'},
 ESRP2:{site:'intron',fraction:.26,motif:'UGG-rich',role:'ESRP family epithelial splicing regulator; positional effect depends on the regulated exon.',source:'https://pmc.ncbi.nlm.nih.gov/articles/PMC4959312/'},
 RBFOX2:{site:'intron',fraction:.35,motif:'UGCAUG',role:'Position-dependent regulator; downstream intronic sites can support upstream exon inclusion.',source:'https://pmc.ncbi.nlm.nih.gov/articles/PMC4959312/'},
 QKI:{site:'intron',fraction:.44,motif:'ACUAAY / UAAY',role:'QKI is linked to lung-cell splicing programs; this is a canonical human structural template, not isoform-specific expression.',source:'https://pmc.ncbi.nlm.nih.gov/articles/PMC3983035/'},
 RBM47:{site:'intron',fraction:.56,motif:'Flanking intronic site',role:'Epithelial splicing regulator in H358 cells. Generic flanking-intron association; no target-specific motif is asserted.',source:'https://pmc.ncbi.nlm.nih.gov/articles/PMC4959312/'},
 SRSF1:{site:'exon5',fraction:.38,motif:'Purine-rich enhancer',role:'SR-protein association with an exonic enhancer; splicing effects remain position and target dependent.',source:'https://pmc.ncbi.nlm.nih.gov/articles/PMC3725064/'},
 HNRNPA1:{site:'exon3',fraction:.52,motif:'UAGG-rich site',role:'Illustrative exonic silencer association; no splice outcome is inferred from RNA expression.',source:'https://pmc.ncbi.nlm.nih.gov/articles/PMC3223206/'}
};
export function rankRBP(records,expression,passes){return Object.keys(RBP_BINDING).sort((a,b)=>Number((expression[b]?.mean??0)>0)-Number((expression[a]?.mean??0)>0)||Number(passes(records.get(b)))-Number(passes(records.get(a)))||(records.get(a)?.fdr??2)-(records.get(b)?.fdr??2)||(expression[b]?.mean??-1)-(expression[a]?.mean??-1)||a.localeCompare(b));}
