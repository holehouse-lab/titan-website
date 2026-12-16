// Colours for the homepage molecular animation, which is drawn on the ink
// hero panel. They are lighter tints of the site's blue, red and yellow
// (see the custom properties at the top of static/site.css) so that thin
// wireframe lines stay visible on a near-black background. Neutral greys
// carry the many proteins that are context rather than focus.

const BLUE = 0x6f82ff;
const BLUE_PALE = 0xa9b4ff;
const RED = 0xff4a3d;
const RED_PALE = 0xff9a92;
const YELLOW = 0xffc800;
const YELLOW_PALE = 0xffe07a;
const WHITE = 0xf4f4f1;
const GREY = 0xa4a6b2;
const GREY_LIGHT = 0xc4c6d0;
const GREY_DARK = 0x6c6e7a;

export const PALETTE = {
  // Splicing scene: each snRNP and its proteins share one colour.
  snRNA: {U1: BLUE_PALE, U2: YELLOW_PALE, U4: RED_PALE, U5: WHITE, U6: BLUE},
  spliceProteins: [GREY, GREY_LIGHT, 0x8c8f9c, 0xb4b6c2],
  // Early recognition factors, in load order: SF1, U2AF1, U2AF2.
  recognition: [YELLOW, RED_PALE, BLUE_PALE],
  // The pre-mRNA: upstream exon, downstream exon and the intron between them.
  exon5: BLUE,
  exon3: RED,
  intron: YELLOW,

  // Transcription scene.
  polymerase: WHITE,
  regulatoryProteins: {TEAD1: RED, YAP1: YELLOW, EP300: BLUE_PALE, YWHAB: GREY, LATS1: GREY_DARK},
  // Colours hard-coded in regulatory-motion.js and regulatory-selection.js,
  // keyed by their original hex value, for the nuclear envelope, DNA strands,
  // base pairs and the transcript.
  regulatorySurroundings: new Map([
    [0x91b6c2, GREY_DARK],
    [0x91bfdb, BLUE_PALE],
    [0xc5b0dd, BLUE],
    [0xc7cbad, GREY],
    [0xb2c9cb, RED_PALE],
    [0x87939b, GREY],
    [0xb6c5ad, GREY],
    [0xc8d4d7, WHITE],
    [0xc9b784, YELLOW_PALE],
    [0xefaa79, RED_PALE],
  ]),
};
