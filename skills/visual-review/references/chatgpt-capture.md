# ChatGPT-specific capture transport

Optional adapter; not a prerequisite for the shared skill. Source: validated experiment and assembled recipe in the Unreal MCP workflow documentation. Check current tool discovery and returned schemas; preserve the validation caveats below.

### 6.4. Recette de référence exécutable par ChatGPT

Le script JS ci-dessous reprend l'algorithme effectivement validé, en ajoutant la découverte dynamique du viewport et quelques vérifications défensives. Il est destiné à une invocation de l'environnement `functions.exec` de ChatGPT, qui fournit `tools`, `text`, `image` et les méthodes Base64 de `Uint8Array`. Ce n'est pas du JavaScript de navigateur ou Node.js. Le script complet réassemblé ici n'a pas été réexécuté depuis le fichier ; son coeur de décodage, validation et redimensionnement est celui qui a été exécuté avec succès.

Pourquoi ce code : dans l'environnement de calcul testé, `Buffer`, `atob`, `btoa`, `OffscreenCanvas`, `DecompressionStream` et `CompressionStream` n'étaient pas disponibles. Ce décodeur PNG/DEFLATE autonome évite tout logiciel supplémentaire, transfert manuel ou fichier intermédiaire. Il prend en charge les PNG 8 bits RGB/RGBA non entrelacés produits par la capture testée ; pour les autres formats, utiliser une bibliothèque d'image fiable si disponible, ou signaler l'incompatibilité. Il ne valide pas les CRC de chaque chunk source ; l'intégrité DEFLATE est contrôlée par Adler-32 et la longueur attendue.

```javascript
const toolset_name = "SceneCaptureToolset.SceneCaptureToolset";
const call = (tool_name, args) => tools.mcp__unreal_mcp__call_tool({
  toolset_name, tool_name, arguments: args
});
const list = await call("ListEditorViewports", {});
const views = list.structuredContent.returnValue;
const visible = views.filter(v => v.bIsVisible && v.kind === "LevelEditor");
const v = visible.find(v => v.bIsLastInteracted) ?? visible[0];
if (!v) throw Error("No visible level editor viewport");
const r = await call("CaptureEditorViewport", {
  viewportId: v.viewportId, bShowUI: false
});
const meta = r.structuredContent.returnValue;
const c = r.content_items?.find(c => c.type === "image");
if (!c?.data || c.mimeType !== "image/png") throw Error("No PNG content block");
if (c.data.length > 12_000_000) throw Error("PNG exceeds safety budget");
const b = Uint8Array.fromBase64(c.data);
const dv = new DataView(b.buffer, b.byteOffset, b.byteLength);
if (b.length < 33 || dv.getUint32(0) !== 0x89504e47 ||
    dv.getUint32(4) !== 0x0d0a1a0a) throw Error("Invalid PNG signature");
let p = 8, parts = [], w = 0, h = 0, channels = 0;
while (p + 12 <= b.length) {
  const n = dv.getUint32(p), t = String.fromCharCode(...b.subarray(p+4,p+8)), s = p+8;
  if (s+n+4 > b.length) throw Error("Truncated PNG chunk");
  if (t === "IHDR") {
    w = dv.getUint32(s); h = dv.getUint32(s+4);
    const type = b[s+9];
    if (b[s+8] !== 8 || b[s+10] !== 0 || b[s+11] !== 0 ||
        b[s+12] !== 0 || ![2,6].includes(type)) throw Error("Unsupported PNG");
    channels = type === 6 ? 4 : 3;
  }
  if (t === "IDAT") parts.push(b.subarray(s,s+n));
  p += n+12;
  if (t === "IEND") break;
}
if (!w || !h || !channels || !parts.length || w*h > 20_000_000)
  throw Error("Invalid or oversized PNG");
if (w !== meta.width || h !== meta.height) throw Error("Metadata size mismatch");
const z = new Uint8Array(parts.reduce((a,x)=>a+x.length,0));
p=0; for (const x of parts) { z.set(x,p); p+=x.length; }
if (z.length < 6 || (z[0]&15)!==8 || ((z[0]<<8)|z[1])%31 || (z[1]&32))
  throw Error("Unsupported zlib stream");
let pos=2,bits=0,nb=0;
function read(n) {
  while(nb<n) { if(pos>=z.length-4) throw Error("EOF"); bits|=z[pos++]<<nb; nb+=8; }
  const v=bits&((1<<n)-1); bits>>>=n; nb-=n; return v;
}
function tree(lens) {
  let max=Math.max(...lens),counts=new Uint32Array(max+1),next=new Uint32Array(max+1);
  for(const l of lens) if(l) counts[l]++;
  let code=0;
  for(let i=1;i<=max;i++){code=(code+counts[i-1])<<1;next[i]=code;}
  const map=new Map();
  for(let i=0;i<lens.length;i++) {
    const l=lens[i];
    if(l){let v=next[l]++,rev=0;for(let j=0;j<l;j++)rev=(rev<<1)|((v>>j)&1);map.set((1<<l)|rev,i);}
  }
  return {map,max};
}
function sym(t) {
  let x=0;
  for(let i=1;i<=t.max;i++){x|=read(1)<<(i-1);const v=t.map.get((1<<i)|x);if(v!==undefined)return v;}
  throw Error("Bad Huffman code");
}
const stride=w*channels,raw=new Uint8Array(h*(stride+1));
let o=0,last=0;
const lb=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
const le=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0];
const db=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577];
const de=[0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13];
while(!last) {
  last=read(1);const type=read(2);
  if(type===0){
    read(nb%8);const n=read(16),nn=read(16);
    if((n^nn)!==65535||o+n>raw.length)throw Error("Bad stored block");
    for(let i=0;i<n;i++)raw[o++]=read(8);continue;
  }
  let lt,dt;
  if(type===1){
    lt=tree(Array.from({length:288},(_,i)=>i<144?8:i<256?9:i<280?7:8));dt=tree(Array(32).fill(5));
  }else if(type===2){
    const nl=read(5)+257,nd=read(5)+1,nc=read(4)+4;
    const order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15],cl=Array(19).fill(0);
    for(let i=0;i<nc;i++)cl[order[i]]=read(3);
    const ct=tree(cl),a=[];
    while(a.length<nl+nd){
      const s=sym(ct);
      if(s<16)a.push(s);
      else{
        if(s===16&&!a.length)throw Error("Bad code repeat");
        const n=s===16?read(2)+3:s===17?read(3)+3:read(7)+11;
        const v=s===16?a[a.length-1]:0;
        if(a.length+n>nl+nd)throw Error("Code repeat overflow");
        for(let j=0;j<n;j++)a.push(v);
      }
    }
    lt=tree(a.slice(0,nl));dt=tree(a.slice(nl));
  }else throw Error("Bad block type");
  while(true){
    const s=sym(lt);
    if(s<256){if(o>=raw.length)throw Error("Output overflow");raw[o++]=s;}
    else if(s===256)break;
    else{
      const i=s-257;if(i>=lb.length)throw Error("Bad length code");
      const n=lb[i]+read(le[i]),d=sym(dt);
      if(d>=db.length)throw Error("Bad distance code");
      const dist=db[d]+read(de[d]);
      if(dist>o||o+n>raw.length)throw Error("Bad copy");
      for(let j=0;j<n;j++){raw[o]=raw[o-dist];o++;}
    }
  }
}
if(o!==raw.length)throw Error("Wrong decoded length");
function adler(a){let x=1,y=0;for(let i=0;i<a.length;i++){x=(x+a[i])%65521;y=(y+x)%65521;}return ((y<<16)|x)>>>0;}
if(adler(raw)!==new DataView(z.buffer).getUint32(z.length-4))throw Error("Adler mismatch");
const pix=new Uint8Array(h*stride);
function paeth(a,b,c){const p=a+b-c,pa=Math.abs(p-a),pb=Math.abs(p-b),pc=Math.abs(p-c);return pa<=pb&&pa<=pc?a:pb<=pc?b:c;}
for(let y=0;y<h;y++){
  const f=raw[y*(stride+1)];
  if(f>4)throw Error("Bad PNG filter");
  for(let x=0;x<stride;x++){
    const i=y*stride+x,a=x>=channels?pix[i-channels]:0,bb=y?pix[i-stride]:0,cc=y&&x>=channels?pix[i-stride-channels]:0;
    pix[i]=(raw[y*(stride+1)+1+x]+(f===0?0:f===1?a:f===2?bb:f===3?((a+bb)>>1):paeth(a,bb,cc)))&255;
  }
}
// Limit the longest edge, preserve aspect ratio, never upscale.
const scale=Math.min(1,768/Math.max(w,h));
const nw=Math.max(1,Math.round(w*scale)),nh=Math.max(1,Math.round(h*scale));
const out=new Uint8Array(nh*(nw*3+1));
for(let y=0;y<nh;y++)for(let x=0;x<nw;x++){
  const x0=Math.floor(x*w/nw),x1=Math.floor((x+1)*w/nw),y0=Math.floor(y*h/nh),y1=Math.floor((y+1)*h/nh),n=(x1-x0)*(y1-y0);
  for(let k=0;k<3;k++){
    let sum=0;for(let yy=y0;yy<y1;yy++)for(let xx=x0;xx<x1;xx++)sum+=pix[(yy*w+xx)*channels+k];
    out[y*(nw*3+1)+1+x*3+k]=Math.round(sum/n);
  }
}
function u32(v){return Uint8Array.of(v>>>24,v>>>16,v>>>8,v);}
function join(a){const v=new Uint8Array(a.reduce((n,x)=>n+x.length,0));let i=0;for(const x of a){v.set(x,i);i+=x.length;}return v;}
const crcTable=Array.from({length:256},(_,i)=>{let c=i;for(let k=0;k<8;k++)c=c&1?0xedb88320^(c>>>1):c>>>1;return c>>>0;});
function chunk(t,d){
  const a=join([Uint8Array.from([...t].map(x=>x.charCodeAt(0))),d]);
  let c=0xffffffff;for(const v of a)c=crcTable[(c^v)&255]^(c>>>8);
  return join([u32(d.length),a,u32((c^0xffffffff)>>>0)]);
}
// Encode a fresh 8-bit RGB PNG using uncompressed zlib blocks.
const blocks=[Uint8Array.of(0x78,0x01)];
for(let i=0;i<out.length;i+=65535){
  const n=Math.min(65535,out.length-i);
  blocks.push(Uint8Array.of(i+n===out.length?1:0,n&255,n>>>8,(~n)&255,((~n)>>>8)&255),out.subarray(i,i+n));
}
blocks.push(u32(adler(out)));
const png=join([b.subarray(0,8),chunk("IHDR",join([u32(nw),u32(nh),Uint8Array.of(8,2,0,0,0)])),chunk("IDAT",join(blocks)),chunk("IEND",new Uint8Array(0))]);
text({sourceBytes:b.length,sourceWidth:w,sourceHeight:h,decodedAdlerVerified:true,
      outputWidth:nw,outputHeight:nh,outputBytes:png.length,metadata:meta.metadata,warnings:meta.warnings});
image("data:image/png;base64,"+png.toBase64());
```

Cette recette suppose le framebuffer opaque habituel d'UE ; la conversion RGB ne traite pas la composition d'un canal alpha non opaque. Sur une image carrée, 768 px peut produire un bloc nettement plus gros que l'exemple panoramique ; si nécessaire abaisser à 512 px ou utiliser un encodeur PNG/JPEG fiable lorsqu'il existe. Si la capture native elle-même dépasse la limite de transport du tunnel, une réduction *après réception* ne peut pas résoudre le problème : tester un viewport temporairement plus petit avec l'accord du mainteneur ou une fonction native de capture réduite si la version la propose. Ne pas modifier définitivement la configuration du rendu pour corriger le transport.
