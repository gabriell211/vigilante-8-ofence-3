(() => {
  "use strict";
  const vertex = `#version 300 es
  layout(location=0) in vec3 point;
  layout(location=1) in vec3 normal;
  uniform vec3 origin,eye,side,top,back,extent;
  uniform vec4 lens;
  uniform bool floorPass;
  out vec3 N,P;
  out vec2 uv;
  void main(){
    uv=vec2(float(gl_VertexID & 1),float((gl_VertexID >> 1) & 1))*2.-1.;
    P=floorPass?vec3(uv.x*extent.x*1.45,-extent.y,uv.y*extent.z*1.65):point+origin;
    N=normal;
    float d=dot(eye-P,back);
    gl_Position=vec4(dot(P,side)*lens.x,dot(P,top)*lens.y,lens.z*d-lens.w,d);
  }`;
  const fragment = `#version 300 es
  precision highp float;
  in vec3 N,P;
  in vec2 uv;
  uniform vec3 eye,side,back,extent,emission,finish;
  uniform vec4 color;
  uniform bool floorPass;
  out vec4 pixel;
  float lobe(vec3 a,vec3 b,float e){return pow(max(dot(a,normalize(b)),0.),e);}
  vec3 env(vec3 r,float blur){
    float y=r.y;
    float h=0.015+blur*0.23;
    vec3 sky=mix(vec3(.055,.058,.07),vec3(.39,.48,.63),smoothstep(-.01-h,.12+h,y));
    sky+=vec3(.33,.29,.24)*smoothstep(-.55,-.13,y)*(1.-smoothstep(-.10,.03,y));
    float strip=abs(y-.58-.17*r.x);
    sky+=vec3(2.9,3.3,4.)*(1.-smoothstep(.043,.06+h,strip))*(.58+.42*r.z);
    sky+=vec3(3.9,2.7,1.55)*lobe(r,vec3(.58,.32,-.76),42.-blur*29.);
    sky+=vec3(.96,1.,1.1)*lobe(r,vec3(-.69,.82,.34),8.);
    sky+=vec3(3.5,3.9,4.)*(1.-smoothstep(.04,.05+h,abs(r.x+.86)))*smoothstep(-.23,.0,y);
    return mix(sky,vec3(.31),blur*blur);
  }
  void main(){
    if(floorPass){
      vec2 t=abs(uv)*vec2(1.43,1.56);
      float a=exp(-2.4*(pow(t.x,4.)+pow(t.y,3.)));
      float contact=exp(-7.*(pow(t.x*.78,8.)+pow(abs(t.y-.69),2.)));
      pixel=vec4(.012,.01,.014, min(.94,.9*a+.44*contact));
      return;
    }
    vec3 v=normalize(eye-P),n=normalize(N);
    if(dot(v,n)<0.)n=-n;
    vec3 r=reflect(-v,n);
    vec3 front=normalize(vec3(back.x,0.,back.z));
    vec3 studio=vec3(dot(r,side),r.y,dot(r,front));
    float m=finish.x, rough=finish.y, coat=finish.z;
    vec3 key=normalize(-.74*side+vec3(0.,1.,0.)+.46*front);
    vec3 rim=normalize(.63*side+vec3(0.,.48,0.)-.72*front);
    float occlusion=smoothstep(0.,.75,P.y/extent.y+1.);
    vec3 irradiance=vec3(.28,.32,.40)*(.95+.4*n.y)
      +vec3(1.14,1.05,.91)*max(dot(n,key),0.)
      +vec3(.75,.83,1.)*max(dot(n,rim),0.);
    vec3 base=color.rgb;
    float edge=pow(1.-clamp(dot(v,n),0.,1.),5.);
    vec3 f=mix(vec3(.034),base,m);
    f=mix(f,vec3(1.-rough*.57),edge);
    vec3 light=base*(1.-m*.79)*irradiance
      +env(studio,rough)*(f+.045*coat)
      +vec3(1.,.94,.82)*(f+.05*coat)*5.*lobe(r,key,12.+230.*pow(1.-rough,3.));
    if(color.a<1.){
      float skyLine=smoothstep(-.1,.16,studio.y+.24*studio.x+.19*P.y/extent.y);
      light+=skyLine*vec3(.031,.053,.081);
    }
    light*=mix(.37,1.,occlusion);
    light+=emission;
    vec3 mapped=light*(2.51*light+.03)/(light*(2.43*light+.59)+.14);
    pixel=vec4(pow(clamp(mapped,0.,1.),vec3(.45455)),mix(color.a,1.,edge*.7));
  }`;
  const add = (a, b) => a.map((x, i) => x + b[i]);
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  // The exported windows share one primitive. Sort its triangles in eye space
  // so a rear pane never paints over a nearer one when the car turns.
  function glassOrder(bytes, pos, idx) {
    const points = new Float32Array(bytes.buffer, bytes.byteOffset + pos.offset, pos.count * 3);
    const original = new Uint16Array(bytes.buffer, bytes.byteOffset + idx.offset, idx.count);
    const sorted = new Uint16Array(idx.count);
    const faces = Array.from({ length: idx.count / 3 }, (_, face) => {
      const i = face * 3,
        a = 3 * original[i],
        b = 3 * original[i + 1],
        c = 3 * original[i + 2];
      return { i, depth: 0, center: [0, 1, 2].map((k) => points[a + k] + points[b + k] + points[c + k]) };
    });
    return (back) => {
      for (const face of faces) face.depth = dot(face.center, back);
      faces.sort((a, b) => a.depth - b.depth);
      let n = 0;
      for (const { i } of faces) {
        sorted[n++] = original[i];
        sorted[n++] = original[i + 1];
        sorted[n++] = original[i + 2];
      }
      return sorted;
    };
  }
  window.Garage3D = class Garage3D {
    constructor(canvas) {
      this.canvas = canvas;
      const gl = (this.gl = canvas.getContext("webgl2", {
        alpha: true,
        antialias: true,
        premultipliedAlpha: true,
      }));
      if (!gl) throw Error("WebGL 2 indisponível");
      const program = (this.program = gl.createProgram());
      for (const [type, src] of [
        [gl.VERTEX_SHADER, vertex],
        [gl.FRAGMENT_SHADER, fragment],
      ]) {
        const s = gl.createShader(type);
        gl.shaderSource(s, src);
        gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
        gl.attachShader(program, s);
        gl.deleteShader(s);
      }
      gl.linkProgram(program);
      if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
      this.u = {};
      for (const name of "origin eye side top back extent lens floorPass color emission finish".split(" "))
        this.u[name] = gl.getUniformLocation(program, name);
      this.parts = [];
      this.buffers = [];
      this.angle = -0.691;
      this.resize = new ResizeObserver(() => this.draw());
      this.resize.observe(canvas);
      this.animate = (t) => {
        if (this.previous) this.angle += Math.min(80, t - this.previous) * 0.00032;
        this.previous = t;
        this.draw();
        this.frame = requestAnimationFrame(this.animate);
      };
    }
    clear() {
      for (const part of this.parts) this.gl.deleteVertexArray(part.vao);
      for (const b of this.buffers) this.gl.deleteBuffer(b);
      this.parts = [];
      this.buffers = [];
    }
    load(buffer, key) {
      const gl = this.gl;
      const view = new DataView(buffer),
        size = view.getUint32(12, true);
      if (view.getUint32(0, true) !== 0x46546c67 || view.getUint32(4, true) !== 2)
        throw Error("GLB inválido");
      const doc = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 20, size)));
      const bytes = new Uint8Array(buffer, 28 + size, view.getUint32(20 + size, true));
      this.clear();
      this.angle = -0.691;
      this.tint = null;
      const id = key.replace(/^v82_/, "").toLowerCase();
      // The Blender exports contain only translations. Keep wheel pivots in the hierarchy.
      const low = [Infinity, Infinity, Infinity],
        high = low.map((v) => -v);
      const gpu = (target) => {
        const obj = gl.createBuffer();
        this.buffers.push(obj);
        gl.bindBuffer(target, obj);
        gl.bufferData(target, bytes, gl.STATIC_DRAW);
        return obj;
      };
      gl.bindVertexArray(null);
      gpu(gl.ARRAY_BUFFER);
      const indices = gpu(gl.ELEMENT_ARRAY_BUFFER);
      const access = (index) => {
        const a = doc.accessors[index],
          v = doc.bufferViews[a.bufferView];
        return { ...a, stride: v.byteStride || 0, offset: (v.byteOffset || 0) + (a.byteOffset || 0) };
      };
      const visit = (index, parent) => {
        const node = doc.nodes[index],
          offset = add(parent, node.translation || [0, 0, 0]);
        for (const child of node.children || []) visit(child, offset);
        if (node.mesh == null) return;
        for (const p of doc.meshes[node.mesh].primitives) {
          const vao = gl.createVertexArray();
          gl.bindVertexArray(vao);
          const pos = access(p.attributes.POSITION),
            idx = access(p.indices);
          [pos, access(p.attributes.NORMAL)].forEach((attr, slot) => {
            gl.vertexAttribPointer(slot, 3, attr.componentType, false, attr.stride, attr.offset);
            gl.enableVertexAttribArray(slot);
          });
          gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indices);
          const mid = offset.map((x, i) => {
            low[i] = Math.min(low[i], pos.min[i] + x);
            high[i] = Math.max(high[i], pos.max[i] + x);
            return x + (pos.min[i] + pos.max[i]) * 0.5;
          });
          const mat = doc.materials[p.material],
            pbr = mat.pbrMetallicRoughness,
            ext = mat.extensions || {};
          const paintable = [id + "_pearl", id + "_enamel", id + " coachwork " + id].includes(
            mat.name.toLowerCase(),
          );
          const emission = (mat.emissiveFactor || [0, 0, 0]).map(
            (v) => v * (ext.KHR_materials_emissive_strength?.emissiveStrength || 1),
          );
          const color = pbr.baseColorFactor || [1, 1, 1, 1];
          const finish = [
            pbr.metallicFactor ?? 1,
            pbr.roughnessFactor ?? 1,
            ext.KHR_materials_clearcoat?.clearcoatFactor || 0,
          ];
          const alpha = color[3] < 1;
          let sortGlass = null;
          if (alpha && idx.componentType === 5123 && !pos.stride) {
            sortGlass = glassOrder(bytes, pos, idx);
            const glass = gl.createBuffer();
            this.buffers.push(glass);
            gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, glass);
            idx.offset = 0;
          }
          this.parts.push({ vao, idx, offset, mid, paintable, emission, color, finish, alpha, sortGlass });
        }
      };
      for (const node of doc.scenes[doc.scene || 0].nodes) visit(node, [0, 0, 0]);
      gl.bindVertexArray(null);
      this.center = high.map((v, i) => (v + low[i]) * 0.5);
      this.extent = high.map((v, i) => (v - low[i]) * 0.5);
      this.draw();
    }
    paint(hex) {
      this.tint = null;
      if (hex) {
        let value = hex.replace(/^#/, "");
        if (value.length === 3) value = value.replace(/./g, "$&$&");
        if (!/^[a-f\d]{6}$/i.test(value)) throw TypeError("Cor inválida");
        this.tint = value
          .match(/../g)
          .map((p) => {
            const v = parseInt(p, 16) / 255;
            return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
          })
          .concat(1);
      }
      this.draw();
    }
    spin(enabled) {
      if (enabled && !this.frame) this.frame = requestAnimationFrame(this.animate);
      if (!enabled) {
        cancelAnimationFrame(this.frame);
        this.frame = this.previous = 0;
      }
    }
    turn(degrees) {
      this.angle += (degrees * Math.PI) / 180;
      this.draw();
    }
    draw() {
      if (!this.parts.length) return;
      const { canvas, gl, u, angle, extent } = this;
      const w = canvas.clientWidth,
        h = canvas.clientHeight;
      if (!w || !h) return;
      const scale = Math.min(2, Math.max(1.3, window.devicePixelRatio || 1), 2048 / Math.max(w, h));
      const width = Math.round(w * scale),
        height = Math.round(h * scale);
      if (canvas.width !== width) canvas.width = width;
      if (canvas.height !== height) canvas.height = height;
      gl.viewport(0, 0, width, height);
      gl.useProgram(this.program);
      gl.depthMask(true);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      const s = Math.sin(angle),
        c = Math.cos(angle),
        a = 0.218;
      const side = [c, 0, -s],
        back = [s * Math.cos(a), Math.sin(a), c * Math.cos(a)],
        top = [-s * Math.sin(a), Math.cos(a), -c * Math.sin(a)];
      const aspect = width / height,
        f = 3.94,
        r = Math.hypot(extent[0], extent[2]);
      // Swept bounds keep the camera stable through a complete turn.
      const dist = Math.max(
        r * Math.hypot(1, (f * 1.06) / aspect) + extent[1] * Math.sin(a),
        r * (Math.cos(a) + f * 1.12 * Math.sin(a)) + extent[1] * (f * 1.12 * Math.cos(a) - Math.sin(a)),
      );
      const near = dist * 0.1,
        far = dist * 3;
      gl.uniform3fv(
        u.eye,
        back.map((v) => v * dist),
      );
      gl.uniform3fv(u.side, side);
      gl.uniform3fv(u.top, top);
      gl.uniform3fv(u.back, back);
      gl.uniform3fv(u.extent, extent);
      gl.uniform4f(u.lens, f / aspect, f, (far + near) / (far - near), (2 * far * near) / (far - near));
      gl.enable(gl.BLEND);
      gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.disable(gl.DEPTH_TEST);
      gl.uniform1i(u.floorPass, 1);
      gl.bindVertexArray(null);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      gl.uniform1i(u.floorPass, 0);
      gl.enable(gl.DEPTH_TEST);
      gl.disable(gl.BLEND);
      this.parts.sort((x, y) =>
        x.alpha === y.alpha ? (x.alpha ? dot(x.mid, back) - dot(y.mid, back) : 0) : x.alpha ? 1 : -1,
      );
      for (const p of this.parts) {
        if (p.alpha) {
          gl.depthMask(false);
          gl.enable(gl.BLEND);
        }
        gl.uniform3fv(
          u.origin,
          p.offset.map((v, i) => v - this.center[i]),
        );
        gl.uniform3fv(u.emission, p.emission);
        gl.uniform3fv(u.finish, p.finish);
        gl.uniform4fv(u.color, (p.paintable && this.tint) || p.color);
        gl.bindVertexArray(p.vao);
        if (p.sortGlass) gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, p.sortGlass(back), gl.DYNAMIC_DRAW);
        gl.drawElements(gl.TRIANGLES, p.idx.count, p.idx.componentType, p.idx.offset);
      }
      gl.bindVertexArray(null);
      gl.depthMask(true);
    }
    dispose() {
      this.spin(false);
      this.resize.disconnect();
      this.clear();
      this.gl.deleteProgram(this.program);
    }
  };
})();
