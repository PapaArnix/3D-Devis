// Visualiseur 3D hors-ligne (Canvas 2D + tri en profondeur + éclairage directionnel)

class SimpleViewer3D {
  constructor(canvasId) {
    this.canvas = document.getElementById(canvasId);
    this.ctx = this.canvas ? this.canvas.getContext("2d") : null;
    this.triangles = [];
    this.yaw = 0.65;
    this.pitch = 0.45;
    this.zoom = 1.0;
    this.dragging = false;
    this.lastX = 0;
    this.lastY = 0;
    this._bindEvents();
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
      this.zoom = Math.max(0.4, Math.min(2.5, this.zoom * (e.deltaY > 0 ? 0.92 : 1.08)));
      this.render();
    });
  }

  setMesh(rawTriangles) {
    if (!rawTriangles || rawTriangles.length === 0) {
      this.triangles = [];
      this.render();
      return;
    }

    // Centre et normalise le modèle dans [-1, 1]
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

    this.triangles = rawTriangles.map((t) => [
      (t[0] - cx) * scale, (t[2] - cz) * scale, (t[1] - cy) * scale,
      (t[3] - cx) * scale, (t[5] - cz) * scale, (t[4] - cy) * scale,
      (t[6] - cx) * scale, (t[8] - cz) * scale, (t[7] - cy) * scale,
    ]);

    this.yaw = 0.65;
    this.pitch = 0.45;
    this.zoom = 1.0;
    this.render();
  }

  render() {
    if (!this.ctx || !this.canvas) return;
    const w = this.canvas.width;
    const h = this.canvas.height;
    const ctx = this.ctx;

    ctx.fillStyle = "#101014";
    ctx.fillRect(0, 0, w, h);

    if (this.triangles.length === 0) return;

    const cosY = Math.cos(this.yaw);
    const sinY = Math.sin(this.yaw);
    const cosP = Math.cos(this.pitch);
    const sinP = Math.sin(this.pitch);
    const fov = Math.min(w, h) * 0.56 * this.zoom;
    const camDist = 3.4;

    const projected = [];
    for (const t of this.triangles) {
      const pts = [];
      let avgZ = 0;
      for (let i = 0; i < 9; i += 3) {
        const x0 = t[i];
        const y0 = t[i + 1];
        const z0 = t[i + 2];

        const x1 = x0 * cosY - z0 * sinY;
        const z1 = x0 * sinY + z0 * cosY;
        const y2 = y0 * cosP - z1 * sinP;
        const z2 = y0 * sinP + z1 * cosP;

        const depth = camDist - z2;
        const persp = fov / Math.max(0.5, depth);
        pts.push(w / 2 + x1 * persp, h / 2 - y2 * persp, x1, y2, z2);
        avgZ += z2;
      }

      // Normale 3D pour backface culling & éclairage
      const ux = pts[7] - pts[2];
      const uy = pts[8] - pts[3];
      const uz = pts[9] - pts[4];
      const vx = pts[12] - pts[2];
      const vy = pts[13] - pts[3];
      const vz = pts[14] - pts[4];

      const nx = uy * vz - uz * vy;
      const ny = uz * vx - ux * vz;
      const nz = ux * vy - uy * vx;

      // Calcul aire écran 2D pour culling fiable
      const area2d = (pts[5] - pts[0]) * (pts[11] - pts[1]) - (pts[10] - pts[0]) * (pts[6] - pts[1]);
      if (area2d === 0) continue;

      const len = Math.hypot(nx, ny, nz) || 1;
      const lnx = nx / len;
      const lny = ny / len;
      const lnz = nz / len;

      // Lumière directionnelle (haut-droite-face)
      const dot = Math.abs(lnx * 0.38 + lny * 0.65 + lnz * 0.66);
      const light = 0.28 + 0.72 * dot;

      projected.push({
        z: avgZ / 3,
        x1: pts[0], y1: pts[1],
        x2: pts[5], y2: pts[6],
        x3: pts[10], y3: pts[11],
        light,
      });
    }

    projected.sort((a, b) => a.z - b.z);

    for (const p of projected) {
      const r = Math.min(255, Math.round(232 * p.light + 22));
      const g = Math.min(255, Math.round(108 * p.light + 12));
      const b = Math.min(255, Math.round(44 * p.light + 10));
      ctx.fillStyle = `rgb(${r},${g},${b})`;
      ctx.strokeStyle = `rgb(${r},${g},${b})`;
      ctx.lineWidth = 0.4;
      ctx.beginPath();
      ctx.moveTo(p.x1, p.y1);
      ctx.lineTo(p.x2, p.y2);
      ctx.lineTo(p.x3, p.y3);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
  }

  captureThumbnail() {
    if (!this.canvas || this.triangles.length === 0) return "";
    const tmp = document.createElement("canvas");
    tmp.width = 160;
    tmp.height = 112;
    const tctx = tmp.getContext("2d");
    tctx.fillStyle = "#ffffff";
    tctx.fillRect(0, 0, tmp.width, tmp.height);
    tctx.drawImage(this.canvas, 0, 0, tmp.width, tmp.height);
    return tmp.toDataURL("image/png");
  }
}

window.SimpleViewer3D = SimpleViewer3D;
