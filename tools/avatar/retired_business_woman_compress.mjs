import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { weld, prune, dedup, quantize, meshopt, compactPrimitive } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
await MeshoptEncoder.ready; await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read('../work/Female_Business_export.glb');
const root = doc.getRoot();
for (const a of root.listAnimations()) if (a.getName() !== 'Default') a.dispose();
for (const mesh of root.listMeshes()) for (const p of mesh.listPrimitives())
  for (const s of ['COLOR_0','COLOR_1','TEXCOORD_1']) if (p.getAttribute(s)) p.setAttribute(s, null);
await doc.transform(dedup(), weld(), prune());

const THRESH = Number(process.env.THRESH ?? 1e-5);
const bodyNode = root.listNodes().find(n => n.getName() === 'Geo_Body');
const mesh = bodyNode.getMesh(); const prim = mesh.listPrimitives()[0];
const n = prim.getAttribute('POSITION').getCount();
const affected = new Uint8Array(n); let maxd = 0;
for (const t of prim.listTargets()) for (const key of ['POSITION']) {
  const a = t.getAttribute(key).getArray();
  for (let i = 0; i < n; i++) { const d = Math.max(Math.abs(a[3*i]), Math.abs(a[3*i+1]), Math.abs(a[3*i+2])); if (d > maxd) maxd = d; if (d > THRESH) affected[i] = 1; }
}
const idx = prim.getIndices().getArray();
const faceIdx = [], restIdx = [];
for (let f = 0; f < idx.length; f += 3) {
  const tri = [idx[f], idx[f+1], idx[f+2]];
  (affected[tri[0]] || affected[tri[1]] || affected[tri[2]] ? faceIdx : restIdx).push(...tri);
}
const restPrim = prim.clone();
for (const t of restPrim.listTargets()) restPrim.removeTarget(t);
restPrim.setIndices(doc.createAccessor().setType('SCALAR').setArray(new Uint32Array(restIdx)).setBuffer(root.listBuffers()[0]));
prim.setIndices(doc.createAccessor().setType('SCALAR').setArray(new Uint32Array(faceIdx)).setBuffer(root.listBuffers()[0]));
compactPrimitive(prim); compactPrimitive(restPrim);
const restMesh = doc.createMesh('Body_Static').addPrimitive(restPrim);
const restNode = doc.createNode('Geo_Body_Static').setMesh(restMesh).setSkin(bodyNode.getSkin())
  .setTranslation(bodyNode.getTranslation()).setRotation(bodyNode.getRotation()).setScale(bodyNode.getScale());
const parent = bodyNode.getParentNode();
if (parent) parent.addChild(restNode); else for (const s of root.listScenes()) if (s.listChildren().includes(bodyNode)) s.addChild(restNode);
bodyNode.setName('Geo_Face');

await doc.transform(prune(),
  quantize({ quantizePosition: 14, quantizeNormal: 10, quantizeTexcoord: 12, quantizeWeight: 8 }),
  meshopt({ encoder: MeshoptEncoder, level: 'high' }));
await io.write('../site/avatars/business_woman_web.glb', doc);
const fv = prim.getAttribute('POSITION').getCount(), rv = restPrim.getAttribute('POSITION').getCount();
console.log(JSON.stringify({maxDelta: maxd, thresh: THRESH, affectedVerts: affected.reduce((s,x)=>s+x,0), faceMeshVerts: fv, staticVerts: rv, faceTris: faceIdx.length/3, staticTris: restIdx.length/3, targets: prim.listTargets().length, names: mesh.getExtras().targetNames.length, morphTexMB: +(fv*64*2*16/1e6).toFixed(1)}));
