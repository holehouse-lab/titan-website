// Display gate only; native records and pooled score membership are unchanged.
export const MIN_FOLD=1.2,MIN_LOG2_FOLD=Math.log2(MIN_FOLD);
const initial=Number(new URLSearchParams(globalThis.location?.search||'').get('fdr')||.05);
let cutoff=[.001,.01,.05,.1].includes(initial)?initial:.05;
export const fdrCutoff=()=>cutoff;
export function setFDR(value){value=Number(value);if(![.001,.01,.05,.1].includes(value))throw Error('Unsupported FDR cutoff');cutoff=value}
export function passesComparison(row,modality='rna'){
 const q=row?.fdr??row?.q,e=row?.log2fc??row?.effect;
 if(!Number.isFinite(q)||q<0||q>cutoff||!Number.isFinite(e)||e===0)return false;
 // Native imputed lipid/ADT and TF scores are differences, not log fold ratios.
 return modality==='rna'?Math.abs(e)+1e-12>=MIN_LOG2_FOLD:true;
}
export const comparisonText=()=>`FDR ≤ ${cutoff}; RNA ≥1.2-fold; imputed/TF scores use FDR only`;
