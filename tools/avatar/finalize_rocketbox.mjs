import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTTextureWebP } from '@gltf-transform/extensions';
import { weld, prune, dedup, quantize, meshopt } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
import fs from 'node:fs';
await MeshoptEncoder.ready; await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read('../work/rocketbox_raw.glb');
const root = doc.getRoot();
doc.createExtension(EXTTextureWebP).setRequired(true);
const tex = (name) => doc.createTexture(name).setImage(new Uint8Array(fs.readFileSync(`../work/tex/${name}.webp`))).setMimeType('image/webp').setURI(`${name}.webp`);
const T = { head_color: tex('head_color'), head_normal: tex('head_normal'), head_mr: tex('head_mr'), body_color: tex('body_color'), body_normal: tex('body_normal'), body_mr: tex('body_mr'), opacity_color: tex('opacity_color') };
for (const m of root.listMaterials()) {
  const k = m.getName();
  if (k === 'head' || k === 'body') {
    m.setBaseColorTexture(T[`${k}_color`]).setNormalTexture(T[`${k}_normal`]).setMetallicRoughnessTexture(T[`${k}_mr`]).setRoughnessFactor(1).setMetallicFactor(0);
  } else if (k === 'opacity') {
    m.setBaseColorTexture(T.opacity_color).setAlphaMode('MASK').setAlphaCutoff(0.35).setDoubleSided(true).setRoughnessFactor(0.7).setMetallicFactor(0);
  }
  console.log('material', k, m.getAlphaMode());
}
await doc.transform(dedup(), weld(), prune(),
  quantize({ quantizePosition: 14, quantizeNormal: 10, quantizeTexcoord: 12, quantizeWeight: 8 }),
  meshopt({ encoder: MeshoptEncoder, level: 'high' }));
await io.write('../site/avatars/rocketbox_female_adult_02.glb', doc);
const mesh = root.listMeshes()[0];
console.log(JSON.stringify({ prims: mesh.listPrimitives().length, verts: mesh.listPrimitives().map(p => p.getAttribute('POSITION').getCount()), targets: mesh.listPrimitives()[0].listTargets().length, targetAttrs: Object.keys(mesh.listPrimitives()[0].listTargets()[0].listSemantics ? {} : {}), names: mesh.getExtras().targetNames?.length, joints: root.listSkins().map(s => s.listJoints().length), anims: root.listAnimations().length }));
