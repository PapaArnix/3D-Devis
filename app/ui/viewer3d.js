// Visualiseur 3D WebGL hors-ligne (Z-buffer matériel, éclairage directionnel, orbite souris & miniature)

class SimpleViewer3D {
  constructor(canvasId) {
    this.canvas = document.getElementById(canvasId);
    this.gl = this.canvas
      ? this.canvas.getContext("webgl", { preserveDrawingBuffer: true, antialias: true }) ||
        this.canvas.getContext("experimental-webgl", { preserveDrawingBuffer: true, antialias: true })
      : null;

    this.vertexCount = 0;
    this.yaw = 0.65;
    this.pitch = 0.45;
    this.zoom = 1.0;
    this.dragging = false;
    this.lastX = 0;
    this.lastY = 0;

    if (this.gl) {
      this._initWebGL();
    }
    this._bindEvents();
  }

  _initWebGL() {
    const gl = this.gl;
    const vsSrc = `
      attribute vec3 aPos;
      attribute vec3 aNorm;
      uniform mat4 uMvp;
      uniform mat3 uNormMat;
      varying vec3 vNorm;
      void main() {
        gl_Position = uMvp * vec4(aPos, 1.0);
        vNorm = normalize(uNormMat * aNorm);
      }
    `;
    const fsSrc = `
      precision mediump float;
      varying vec3 vNorm;
      void main() {
        vec3 n = normalize(vNorm);
        vec3 lightDir = normalize(vec3(0.45, 0.75, 0.65));
        float diff = abs(dot(n, lightDir));
        float light = 0.28 + 0.72 * diff;
        vec3 baseColor = vec3(0.91, 0.424, 0.173); // #e86c2c
        gl_FragColor = vec4(baseColor * light + vec3(0.05, 0.02, 0.01), 1.0);
      }
    `;

    const compile = (type, src) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, src);
      gl.compileShader(s);
      return s;
    };

    const prog = gl.createProgram();
    gl.attachShader(prog, compile(gl.VERTEX_SHADER, vsSrc));
    gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, fsSrc));
    gl.linkProgram(prog);
    gl.useProgram(prog);

    this.prog = prog;
    this.aPos = gl.getAttribLocation(prog, "aPos");
    this.aNorm = gl.getAttribLocation(prog, "aNorm");
    this.uMvp = gl.getUniformLocation(prog, "uMvp");
    this.uNormMat = gl.getUniformLocation(prog, "uNormMat");

    this.posBuf = gl.createBuffer();
    this.normBuf = gl.createBuffer();

    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LEQUAL);
  }

  _bindEvents() {
    if (!this.canvas) return;
    this.canvas.addEventListener("mousedown", (e) => {
      this.dragging = true;
      this.lastX = e.clientX;
      this.lastY = e.clientY;
    });
    window.addEventListener("mouseup", () => {
      this.dragging = false;
    });
    window.addEventListener("mousemove", (e) => {
      if (!this.dragging) return;
      const dx = e.clientX - this.lastX;
      const dy = e.clientY - this.lastY;
      this.lastX = e.clientX;
      this.lastY = e.clientY;
      this.yaw += dx * 0.012;
      this.pitch = Math.max(-1.45, Math.min(1.45, this.pitch + dy * 0.012));
      this.render();
    });
    this.canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      this.zoom = Math.max(0.35, Math.min(3.5, this.zoom * (e.deltaY > 0 ? 0.92 : 1.08)));
      this.render();
    });
  }

  setMesh(rawTriangles) {
    if (!this.gl) return;
    const gl = this.gl;

    if (!rawTriangles || rawTriangles.length === 0) {
      this.vertexCount = 0;
      this.render();
      return;
    }

    // Calcule la boîte englobante sur toutes les coordonnées
    let minX = Infinity, minY = Infinity, minZ = Infinity;
    let maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;
    for (const t of rawTriangles) {
      for (let i = 0; i < 9; i += 3) {
        if (t[i] < minX) minX = t[i];
        if (t[i] > maxX) maxX = t[i];
        if (t[i + 1] < minY) minY = t[i + 1];
        if (t[i + 1] > maxY) maxY = t[i + 1];
        if (t[i + 2] < minZ) minZ = t[i + 2];
        if (t[i + 2] > maxZ) maxZ = t[i + 2];
      }
    }

    const cx = (minX + maxX) / 2;
    const cy = (minY + maxY) / 2;
    const cz = (minZ + maxZ) / 2;
    const span = Math.max(maxX - minX, maxY - minY, maxZ - minZ, 1e-5);
    const scale = 1.65 / span;

    const triCount = rawTriangles.length;
    const positions = new Float32Array(triCount * 9);
    const normals = new Float32Array(triCount * 9);

    for (let idx = 0; idx < triCount; idx++) {
      const t = rawTriangles[idx];
      // Conversion Z-up (CAD/3MF/STL) -> Y-up (WebGL)
      const x1 = (t[0] - cx) * scale, y1 = (t[2] - cz) * scale, z1 = -(t[1] - cy) * scale;
      const x2 = (t[3] - cx) * scale, y2 = (t[5] - cz) * scale, z2 = -(t[4] - cy) * scale;
      const x3 = (t[6] - cx) * scale, y3 = (t[8] - cz) * scale, z3 = -(t[7] - cy) * scale;

      const base = idx * 9;
      positions[base] = x1; positions[base + 1] = y1; positions[base + 2] = z1;
      positions[base + 3] = x2; positions[base + 4] = y2; positions[base + 5] = z2;
      positions[base + 6] = x3; positions[base + 7] = y3; positions[base + 8] = z3;

      const ux = x2 - x1, uy = y2 - y1, uz = z2 - z1;
      const vx = x3 - x1, vy = y3 - y1, vz = z3 - z1;
      let nx = uy * vz - uz * vy;
      let ny = uz * vx - ux * vz;
      let nz = ux * vy - uy * vx;
      const len = Math.hypot(nx, ny, nz) || 1;
      nx /= len; ny /= len; nz /= len;

      normals[base] = nx; normals[base + 1] = ny; normals[base + 2] = nz;
      normals[base + 3] = nx; normals[base + 4] = ny; normals[base + 5] = nz;
      normals[base + 6] = nx; normals[base + 7] = ny; normals[base + 8] = nz;
    }

    this.vertexCount = triCount * 3;

    gl.bindBuffer(gl.ARRAY_BUFFER, this.posBuf);
    gl.bufferData(gl.ARRAY_BUFFER, positions, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(this.aPos);
    gl.vertexAttribPointer(this.aPos, 3, gl.FLOAT, false, 0, 0);

    gl.bindBuffer(gl.ARRAY_BUFFER, this.normBuf);
    gl.bufferData(gl.ARRAY_BUFFER, normals, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(this.aNorm);
    gl.vertexAttribPointer(this.aNorm, 3, gl.FLOAT, false, 0, 0);

    this.yaw = 0.65;
    this.pitch = 0.45;
    this.zoom = 1.0;
    this.render();
  }

  render() {
    if (!this.gl || !this.canvas) return;
    const gl = this.gl;
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.clearColor(0.063, 0.063, 0.078, 1.0); // #101014
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

    if (this.vertexCount === 0) return;

    const aspect = this.canvas.width / Math.max(1, this.canvas.height);
    const cy = Math.cos(this.yaw), sy = Math.sin(this.yaw);
    const cp = Math.cos(this.pitch), sp = Math.sin(this.pitch);

    // Matrice rotation: R_x(pitch) * R_y(yaw)
    const r00 = cy,      r01 = 0,   r02 = -sy;
    const r10 = sp * sy, r11 = cp,  r12 = sp * cy;
    const r20 = cp * sy, r21 = -sp, r22 = cp * cy;

    // Perspective simple + translation Z = -3.0
    const f = 1.8 * this.zoom;
    const near = 0.2, far = 20.0;
    const nf = 1.0 / (near - far);
    const p00 = f / aspect;
    const p11 = f;
    const p22 = (far + near) * nf;
    const p23 = -1.0;
    const p32 = 2.0 * far * near * nf;

    const tz = -3.0;
    // Mvp = P * T(0,0,tz) * R (column-major pour WebGL)
    const mvp = new Float32Array([
      p00 * r00, p11 * r10, p22 * r20, p23 * r20,
      p00 * r01, p11 * r11, p22 * r21, p23 * r21,
      p00 * r02, p11 * r12, p22 * r22, p23 * r22,
      0,         0,         p22 * tz + p32, p23 * tz,
    ]);

    const normMat = new Float32Array([
      r00, r10, r20,
      r01, r11, r21,
      r02, r12, r22,
    ]);

    gl.uniformMatrix4fv(this.uMvp, false, mvp);
    gl.uniformMatrix3fv(this.uNormMat, false, normMat);
    gl.drawArrays(gl.TRIANGLES, 0, this.vertexCount);
  }

  captureThumbnail() {
    if (!this.canvas || this.vertexCount === 0) return "";
    this.render();
    const tmp = document.createElement("canvas");
    tmp.width = 160;
    tmp.height = 112;
    const tctx = tmp.getContext("2d");
    tctx.fillStyle = "#101014";
    tctx.fillRect(0, 0, tmp.width, tmp.height);
    tctx.drawImage(this.canvas, 0, 0, tmp.width, tmp.height);
    return tmp.toDataURL("image/png");
  }
}

window.SimpleViewer3D = SimpleViewer3D;
