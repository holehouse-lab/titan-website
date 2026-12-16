// Measure distance to a triangle edge in physical pixels so edges can be finer
// than the one-pixel minimum supported by native WebGL wireframes.
export function fineMeshLines(material) {
  material.wireframe = false;
  material.onBeforeCompile = shader => {
    shader.vertexShader = 'attribute vec3 edgeCoordinate; varying vec3 vEdge;\n' +
      shader.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvEdge = edgeCoordinate;');
    shader.fragmentShader = 'varying vec3 vEdge;\n' +
      shader.fragmentShader.replace('#include <color_fragment>', `#include <color_fragment>
        vec3 edgePixels = vEdge / max(fwidth(vEdge), vec3(0.00001));
        float distanceToEdge = min(min(edgePixels.x, edgePixels.y), edgePixels.z);
        float coverage = 1.0 - smoothstep(0.0, 0.72, distanceToEdge);
        if (coverage <= 0.0) discard;
        diffuseColor.a *= coverage;`);
  };
  return material;
}
