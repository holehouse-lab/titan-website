import {passesComparison} from './comparison-filter.js';
export const significant=r=>passesComparison(r,r?.modality||'rna');
export function record(meta,pack,mod,g,unit='preferred'){
 const ids=(unit==='preferred'?pack.preferred:pack.alternatives)[mod]?.[g];
 if(!ids?.length)return null;
 // No fallback across replicate units or methods.
 const rows=ids.map(i=>({...Object.fromEntries(meta.schema.map((k,j)=>[k,pack.rows[i][j]])),modality:mod}));
 if(unit==='preferred'&&rows.length!==1)throw Error('Ambiguous preferred evidence: '+g);
 return unit==='preferred'?rows[0]:rows;
}
export function evidenceColor(r,arm){return !r?0x87939b:arm&&significant(r)?r.log2fc>0?0xff7665:0x52a7ff:0xb2c9cb}
export function rankGenes(meta,pack,genes,mod='rna'){
 return [...genes].sort((a,b)=>{const x=record(meta,pack,mod,a),y=record(meta,pack,mod,b);return Number(significant(y))-Number(significant(x))||(x?.fdr??2)-(y?.fdr??2)||a.localeCompare(b)});
}
export function targetCandidates(meta,pack,key,factor){
 const byGene=new Map();for(const e of pack.networks[key]){
  if(!e.regulators.includes(factor))continue;
  if(!byGene.has(e.target))byGene.set(e.target,{gene:e.target,edges:[],rna:record(meta,pack,'rna',e.target)});
  byGene.get(e.target).edges.push({...e,result:e.feature?record(meta,pack,'grn',e.feature):null});
 }
 return [...byGene.values()].sort((a,b)=>Number(significant(b.rna))-Number(significant(a.rna))||(a.rna?.fdr??2)-(b.rna?.fdr??2)||a.gene.localeCompare(b.gene));
}
export function selectTargets(candidates,limit=3){
 // Include both directions when supported, then fill by the declared RNA-FDR rank.
 const chosen=[];for(const sign of [1,-1]){const x=candidates.find(x=>significant(x.rna)&&Math.sign(x.rna.log2fc)===sign);if(x)chosen.push(x)}
 for(const x of candidates)if(chosen.length<limit&&!chosen.includes(x))chosen.push(x);
 return chosen.slice(0,limit);
}
export function actorGenes(meta,pack,key,factor){
 const m=meta.families[key],genes=[factor,...m.core,...rankGenes(meta,pack,m.cofactors).slice(0,2)];
 if(key==='ap1'){
  const partner=rankFactors(meta,pack,m.factors.filter(g=>factor.startsWith('JUN')?g.startsWith('FOS'):g.startsWith('JUN')))[0];
  if(partner)genes.push(partner);
 }
 return [...new Set(genes)];
}

// A display-only view over the complete saved pack; source rows/indexes are never mutated.
export function analysisPack(meta,source,unit){
 if(!['pseudobulk','metacell'].includes(unit))throw Error('Unknown regulatory analysis unit: '+unit);
 const preferred={},alternatives={},col=meta.schema.indexOf('replicate_unit');
 for(const mod of new Set([...Object.keys(source.preferred),...Object.keys(source.alternatives)])){
  preferred[mod]={};alternatives[mod]={};
  for(const gene of new Set([...Object.keys(source.preferred[mod]||{}),...Object.keys(source.alternatives[mod]||{})])){
   const ids=[...new Set([...(source.preferred[mod]?.[gene]||[]),...(source.alternatives[mod]?.[gene]||[])])];
   const selected=ids.filter(i=>source.rows[i][col]===unit),other=ids.filter(i=>source.rows[i][col]!==unit);
   if(selected.length>1)throw Error('Ambiguous '+unit+' evidence: '+mod+' '+gene);
   if(selected.length)preferred[mod][gene]=selected;
   if(other.length)alternatives[mod][gene]=other;
  }
 }
 return {...source,selectedUnit:unit,preferred,alternatives};
}
export function rankFactors(meta,pack,genes){
 const score=g=>{const tf=record(meta,pack,'grn_tf',g),rna=record(meta,pack,'rna',g);return significant(tf)?[0,tf.fdr]:significant(rna)?[1,rna.fdr]:tf?[2,tf.fdr??2]:rna?[3,rna.fdr??2]:[4,2]};
 return [...genes].sort((a,b)=>{const x=score(a),y=score(b);return x[0]-y[0]||x[1]-y[1]||a.localeCompare(b)});
}

// Display priority only. The saved TF, RNA, and network rows are never changed.
export function regulatoryPriority(meta,pack,gene){
 const tf=record(meta,pack,'grn_tf',gene),rna=record(meta,pack,'rna',gene);
 return {gene,tf,rna,tfSupported:significant(tf),rnaSupported:significant(rna)};
}
export function rankRegulatoryFactors(meta,pack,genes){
 return [...genes].map(g=>regulatoryPriority(meta,pack,g)).sort((a,b)=>
  Number(b.tfSupported)-Number(a.tfSupported)||
  Number(b.rnaSupported)-Number(a.rnaSupported)||
  (a.tfSupported?a.tf.fdr:2)-(b.tfSupported?b.tf.fdr:2)||
  (a.rnaSupported?a.rna.fdr:2)-(b.rnaSupported?b.rna.fdr:2)||
  a.gene.localeCompare(b.gene));
}
export function rankRegulatoryFamilies(meta,pack){
 return Object.keys(meta.families).map((key,order)=>{
  const m=meta.families[key],ranked=rankRegulatoryFactors(meta,pack,m.factors);
  const supported=ranked.filter(x=>x.tfSupported||x.rnaSupported);
  const best=supported[0];
  return {key,order,ranked,supported:supported.length,bestFdr:best?(best.tfSupported?best.tf.fdr:best.rna.fdr):Infinity};
 }).sort((a,b)=>Number(b.supported>0)-Number(a.supported>0)||a.bestFdr-b.bestFdr||b.supported-a.supported||a.order-b.order);
}
