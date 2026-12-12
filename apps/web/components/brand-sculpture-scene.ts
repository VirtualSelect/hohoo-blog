import * as T from "three";
import { SVGLoader } from "three/addons/loaders/SVGLoader.js";

import type { ArtworkDesign } from "./theme-artwork-config";

// Keep the enamel and the two metals independent. Changing the finish
// preserves the geometry and the reader's viewing angle.
type Finish = [
  face: number,
  side: number,
  base: number,
  orbit: number,
  edge: number,
  star: number,
];
const finishes: Record<ArtworkDesign, Finish> = {
  space: [0x6997e8, 0x294181, 0x192859, 0xc1e5ff, 0x79a1da, 0xbbdfff],
  clear: [0x214fc3, 0x14357e, 0x142342, 0xb7c9dd, 0x586d8c, 0xdbe9ff],
  classic: [0x363f40, 0x232d30, 0x172021, 0xcda775, 0x826a4c, 0xffdaa1],
  garden: [0x21574a, 0x124036, 0x0e3029, 0xe8bb68, 0xb38a46, 0xffe1ad],
  photo: [0xa76531, 0x693619, 0x321e13, 0xffdaac, 0xa8744d, 0xffdbaf],
  construct: [0xc63721, 0x811a10, 0x211d1c, 0x68666a, 0x3d3c3e, 0xffbb80],
  map: [0x087884, 0x07515e, 0x0e313e, 0x8acdd9, 0x427b88, 0xadf8ff],
  chapters: [0x842239, 0x501526, 0x33121e, 0xefbd7c, 0x9a6d3d, 0xffd293],
};

// Use the actual mark, including its optical centre. SVG y increases downwards.
function contours(svg: string) {
  const { paths } = new SVGLoader().parse(svg);
  if (paths.length !== 4 || paths.some((path) => path.subPaths.length !== 1))
    throw new Error("Expected the three Startrail H outlines and star");
  return paths.map(
    (path) =>
      new T.Shape(
        path.subPaths[0]
          .getPoints(28)
          .map(({ x, y }) => new T.Vector2(x - 110, 158 - y)),
      ),
  );
}

function release(scene: T.Scene) {
  const materials = new Set<T.Material>();
  scene.traverse((object) => {
    if (!(object instanceof T.Mesh)) return;
    object.geometry.dispose();
    if (object instanceof T.InstancedMesh) object.dispose();
    for (const m of [object.material].flat()) materials.add(m);
  });
  materials.forEach((material) => material.dispose());
}

function reflections(renderer: T.WebGLRenderer) {
  const studio = new T.Scene();
  studio.background = new T.Color(0x353c3b);
  const generator = new T.PMREMGenerator(renderer);
  function panel(
    x: number,
    y: number,
    z: number,
    width: number,
    height: number,
    power: number,
    color = 0xffffff,
  ) {
    const panel = new T.Mesh(
      new T.PlaneGeometry(width, height),
      new T.MeshBasicMaterial({
        color: new T.Color(color).multiplyScalar(power),
        side: T.DoubleSide,
      }),
    );
    panel.position.set(x, y, z);
    panel.lookAt(0, 0, 0);
    studio.add(panel);
  }
  try {
    panel(-4, 6, 1, 7, 4, 5);
    panel(-6, 1, 1, 1.3, 8, 11);
    panel(1, 3, 6, 10, 2.5, 2.1);
    panel(6, 2, -1, 2, 9, 7, 0xfff4e2);
    panel(3, 2, -6, 7, 6, 2.4);
    panel(0, -4, 0, 10, 10, 0.89, 0xffe8bf);
    panel(-3, 0, 5, 0.65, 7, 2.9);
    panel(0, 0, 5, 3, 2, 0.15);
    return generator.fromScene(studio, 0.023);
  } finally {
    release(studio);
    generator.dispose();
  }
}

// The enamel grain and star highlights stay anchored to the local geometry.
function finish(
  material: T.MeshStandardMaterial,
  shade: string,
  glow?: T.Color,
) {
  material.onBeforeCompile = (shader) => {
    if (glow) shader.uniforms.starGlow = { value: glow };
    shader.vertexShader =
      "varying vec3 vPoint;\n" +
      shader.vertexShader.replace(
        "#include <begin_vertex>",
        "#include <begin_vertex>\n vPoint=position;",
      );
    shader.fragmentShader =
      (glow ? "uniform vec3 starGlow;\n" : "") +
      "varying vec3 vPoint;\n" +
      shader.fragmentShader.replace(
        "#include <opaque_fragment>",
        shade + "\n#include <opaque_fragment>",
      );
  };
  material.customProgramCacheKey = () => shade;
}

function build(scene: T.Scene, shapes: T.Shape[]) {
  const root = new T.Group();
  scene.add(root);
  root.position.y = 6;
  const mark = new T.Group();
  root.add(mark);
  mark.position.x = -9;
  const light = new T.DirectionalLight(0xfffcf0, 1.7);
  light.position.set(-4, 7, 4);
  const rim = new T.DirectionalLight(0xffedce, 2.2);
  rim.position.set(2, 5, -6);
  scene.add(light, rim);

  const metal = (metalness: number, roughness: number) =>
    new T.MeshStandardMaterial({ metalness, roughness });
  const brass = metal(0.91, 0.25),
    antique = metal(0.98, 0.22),
    face = metal(0.34, 0.35),
    dark = metal(0.47, 0.29),
    side = metal(0.25, 0.36);
  const jewel = brass.clone(),
    base = face.clone();
  const glow = new T.Color();
  function recolor(design: ArtworkDesign) {
    const [enamel, edge, foot, orbit, rimColor, star] = finishes[design];
    face.color.setHex(enamel);
    base.color.copy(face.color);
    side.color.setHex(edge);
    dark.color.setHex(foot);
    brass.color.setHex(orbit);
    jewel.color.copy(brass.color);
    antique.color.setHex(rimColor);
    glow.setHex(star);
  }
  finish(
    face,
    `
    float band = (vPoint.x+.56*vPoint.y)/150.;
    float n=fract(sin(dot(floor(vPoint.xy*4.),vec2(12.9898,78.233)))*43758.5453);
    outgoingLight *= .85+.13*n+.49*cos(3.5*band+1.95)+.25*smoothstep(.44,.48,band);
    outgoingLight += vec3(.045,.065,.052)*exp(-18.*pow(abs(band+.34),2.));`,
  );
  finish(
    jewel,
    `
    float u = (vPoint.x-126.+.58*(vPoint.y-109.))/33.;
    outgoingLight*=.84+.56*cos(5.*u+.5);
    outgoingLight+=starGlow*(.12+1.4*exp(-12.*pow(abs(u+.32),2.))+.54*exp(-40.*pow(abs(u-.5),2.)));`,
    glow,
  );
  finish(
    base,
    `
    float r=length(vPoint.xz);
    outgoingLight*=.05+.14*smoothstep(10.,108.,r)+.025*cos(.06*vPoint.x);`,
  );

  function layer(
    shape: T.Shape,
    z: number,
    depth: number,
    bevel: number,
    front: T.Material,
    sides = front,
  ) {
    const geometry = new T.ExtrudeGeometry(shape, {
      depth,
      bevelThickness: bevel,
      bevelSize: bevel,
      bevelSegments: 8,
    });
    const mesh = new T.Mesh(geometry, [front, sides]);
    mesh.position.z = z;
    mark.add(mesh);
    return mesh;
  }
  for (const shape of shapes.slice(0, 3)) {
    layer(shape, -29, 12, 3, dark, side);
    layer(shape, -14, 1.5, 2.15, brass);
    layer(shape, -10, 22, 3.35, dark, side);
    layer(shape, 15.7, 2.9, 3.6, brass);
    layer(shape, 22.2, 4.8, 2, face);
  }
  layer(shapes[3], 30, 16, 2.6, jewel, brass).position.set(18, -1, 30);
  const ring = new T.Group();
  root.add(ring);
  ring.rotation.set(1.29, 0, 0.29, "ZXY");
  ring.position.set(-2, -36, -2);
  ring.add(
    new T.Mesh(new T.TorusGeometry(208, 1.2, 12, 240), brass),
    new T.Mesh(new T.TorusGeometry(215, 0.36, 12, 240), antique),
  );
  for (const [a, size, material] of [
    [3.69, 9.2, brass],
    [0.72, 6, face],
    [0.61, 2.5, brass],
    [2.76, 3, brass],
    [5.94, 5.4, brass],
  ] as const) {
    const dot = new T.Mesh(new T.SphereGeometry(size, 40, 28), material);
    dot.position.set(208 * Math.cos(a), 208 * Math.sin(a), 0);
    ring.add(dot);
  }
  const dial = new T.Group();
  root.add(dial);
  dial.position.y = -151;
  dial.rotation.x = 0.21;
  for (const [radius, y, height, material] of [
    [123, -8, 4, antique],
    [124, -3, 7, dark],
    [124, 2, 3, brass],
    [122, 5, 3, base],
  ] as const) {
    const disc = new T.Mesh(
      new T.CylinderGeometry(radius, radius, height, 150),
      material,
    );
    disc.position.y = y;
    dial.add(disc);
  }
  const ticks = new T.InstancedMesh(new T.BoxGeometry(), brass, 100);
  const tick = new T.Object3D();
  for (let i = 0; i < ticks.count; i++) {
    const length = i % 5 ? 4 : 9,
      a = (i * Math.PI) / 50;
    tick.scale.set(i % 5 ? 0.55 : 1, 0.5, length);
    tick.position.set(
      (119 - length / 2) * Math.sin(a),
      6.55,
      (119 - length / 2) * Math.cos(a),
    );
    tick.rotation.y = a;
    tick.updateMatrix();
    ticks.setMatrixAt(i, tick.matrix);
  }
  const top = new T.Mesh(new T.TorusGeometry(99, 0.6, 8, 180), brass);
  top.rotation.x = Math.PI / 2;
  top.position.y = 6.55;
  dial.add(ticks, top);
  return { mark, ring, recolor };
}

// No animation loop. Only an explicit interaction requests another frame.
export function createBrandScene(
  canvas: HTMLCanvasElement,
  svg: string,
  design: ArtworkDesign,
) {
  const outlines = contours(svg);
  const context = canvas.getContext("webgl2", {
    alpha: true,
    antialias: true,
    powerPreference: "low-power",
  });
  if (!context) throw new Error("WebGL2 unavailable");
  const renderer = new T.WebGLRenderer({
    canvas,
    context,
    alpha: true,
    antialias: true,
  });
  const scene = new T.Scene();
  let environment: T.WebGLRenderTarget | undefined;
  function dispose() {
    release(scene);
    environment?.dispose();
    renderer.dispose();
    renderer.forceContextLoss();
  }
  try {
    const width = matchMedia("(max-width: 700px)").matches ? 960 : 1440;
    renderer.setSize(width, (width * 27) / 32, false);
    renderer.toneMapping = T.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.04;
    environment = reflections(renderer);
    scene.environment = environment.texture;
    const camera = new T.OrthographicCamera(-244, 244, 206, -206, 1, 1900);
    camera.position.z = 660;
    const { mark, ring, recolor } = build(scene, outlines);
    recolor(design);
    let yaw = 0,
      pitch = 0;
    function draw() {
      mark.rotation.set(0.163 + pitch, -0.36 + yaw, 0.03, "YXZ");
      ring.rotation.z = 0.29 + Math.sin(yaw) * 0.16;
      renderer.render(scene, camera);
    }
    return {
      setDesign(next: ArtworkDesign) {
        recolor(next);
        draw();
      },
      rotate(dx: number, dy: number) {
        yaw += dx;
        pitch = T.MathUtils.clamp(pitch + dy, -0.4, 0.33);
        draw();
      },
      reset() {
        yaw = pitch = 0;
        draw();
      },
      dispose,
    };
  } catch (error) {
    dispose();
    throw error;
  }
}

export type BrandScene = ReturnType<typeof createBrandScene>;
