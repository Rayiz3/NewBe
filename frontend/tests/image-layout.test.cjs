const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm'),ts=require('typescript');
const {createStore}=require('zustand/vanilla');const exports_={};
vm.runInNewContext(ts.transpileModule(fs.readFileSync(require.resolve('../systems/imageLayout.tsx'),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText,{exports:exports_,require:name=>name==='zustand'?{create:createStore}:{Dimensions:{get:()=>({width:360})}}});
const {imageHeightForWidth,backgroundFrame,measureProfile,useImageLayoutStore}=exports_;
test('profile uses measured dp width and the 1080:740 asset ratio',()=>{
 for(const width of [320,360,412,432,800]){
  measureProfile({nativeEvent:{layout:{width}}});
  assert.equal(useImageLayoutStore.getState().profileWidth,width);
  const height=imageHeightForWidth(width,1080,740);
  assert.ok(Math.abs(height-width*740/1080)<1e-8);
 }
});
test('background fills tall phones at height-derived scale and stays centered',()=>{
 for(const [w,h] of [[360,780],[360,900],[412,950],[800,600]]){
  const f=backgroundFrame(w,h,1080,2340);
  assert.ok(f.width>=w-1e-8&&f.height>=h-1e-8);
  assert.ok(Math.abs(f.width/f.height-1080/2340)<1e-8);
  assert.equal(f.left,(w-f.width)/2);
  if(h/w>=2340/1080)assert.ok(Math.abs(f.height-h)<1e-8);
 }
});
