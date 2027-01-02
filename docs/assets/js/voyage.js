/*
 * Copyright 2025-2027 Scott Gigawatt
 *
 * SPDX-License-Identifier: Apache-2.0
 *
 * voyage.js: Draw WebGL trails with an animated SVG fallback on the homepage.
 */

/* global document$ */

(() => {
  "use strict";

  //
  // Sample the authored curves once. Each vertex carries its distance along the
  // stroke, drawing order, color and a phase shared by the entire stroke.
  //
  function shipPoints(art) {
    const points = [];
    const groups = art.querySelectorAll(".ship path");
    groups.forEach((path, index) => {
      const group = path.parentElement;
      const length = path.getTotalLength();
      const count = Math.ceil(length * 1.6);
      const delay = parseFloat(getComputedStyle(group).getPropertyValue("--delay")) || 0;
      const ports = path.hasAttribute("stroke-dasharray");
      const type = group.matches(".gold")
        ? 1
        : group.matches(".wake")
          ? 2
          : group.matches(".seams, .rigging")
            ? 3
            : 0;

      for (let i = 0; i <= count; i++) {
        const fraction = i / count;
        const distance = length * fraction;

        if (ports && distance % 22 > 4) continue;

        const { x, y } = path.getPointAtLength(distance);
        points.push(x, y, fraction, delay, type, index * 1.27);
      }
    });

    //
    // Long, curling streamlines follow the wake and peel away at the bow.
    // The shader spreads these into ribbons that roll through the foreground.
    //
    for (let strand = 0; strand < 12; strand++) {
      for (let i = 0; i <= 1200; i++) {
        const u = i / 1200;
        const angle = 6.283 * u;
        const x = 395 + 343 * Math.cos(angle);
        const y = 486 + 73 * Math.sin(angle) - 44 * Math.cos(angle);
        points.push(x, y, u, 0, 4, strand);
      }
    }

    //
    // Loop a second family of fine strands around the compass. Keep the
    // highlights together so viewers can follow a single traveling crest.
    //
    for (let strand = 0; strand < 7; strand++) {
      for (let i = 0; i <= 2200; i++) {
        const u = i / 2200;
        const angle = 2 * Math.PI * u;
        points.push(400 + 323 * Math.cos(angle), 330 + 220 * Math.sin(angle), u, 0, 5, strand);
      }
    }
    return new Float32Array(points);
  }

  //
  // Lighting travels along each stroke. A second, softer pass provides a halo
  // without blurring the fine rigging or allocating a full-screen bloom texture.
  //
  const vertex = `
    attribute vec2 position;
    attribute vec4 stroke;
    uniform float time, scale, halo, night;
    uniform vec2 tilt;
    varying vec4 light;

    void main() {
      float u = stroke.x, kind = stroke.z, seed = stroke.w;
      float progress = smoothstep(0., 1.65, time - stroke.y);
      float head = fract(time * (0.12 + 0.035 * sin(seed)) + seed * 0.1);
      float trail = exp(-9. * fract(head - u));
      float spark = exp(-100. * fract(head - u));
      vec2 p = position - vec2(400., 330.);
      float depth = sin(3.14159 * u) * 36.;
      float power = 0.55 + 0.85 * trail + 1.7 * spark;
      float gold = float(kind == 1.);
      float size = 2.9;

      if (kind == 5.) {
        float angle = u * 6.283;
        float curl = 2. * angle + time * 0.32 + seed * 0.09;
        float crest = fract(time * 0.074 - u - seed * 0.004);
        depth = 82. * cos(angle);
        p.x += 24. * sin(curl) + (seed - 3.) * 4.;
        p.y += 58. * cos(curl) - 42. * sin(3. * angle + time * 0.23) + seed * 2.;
        spark = exp(-170. * crest);
        power = (0.045 + 0.55 * exp(-12. * crest) + spark) * smoothstep(0., 1., time);
        gold = step(3.5, seed);
        size = 1.7;
      } else if (kind == 4.) {
        float angle = 6.283 * u;
        float twist = angle * 3. + 0.64 * time + seed * 0.16;
        depth = 95. * sin(angle);
        p.x += 13. * cos(twist) + (seed - 5.) * 3.;
        p.y += 25. * sin(twist) + 7. * cos(6. * angle - time) + (seed - 5.) * 1.6;
        power = (0.018 + 0.31 * trail + 0.9 * spark) * (0.65 + 0.35 * sin(angle));
        gold = step(8.5, seed);
        size = 2.2;
      } else if (kind == 2.) {
        p.y += sin(p.x * 0.04 - time * 1.3 + seed) * 4.;
        power *= 0.58;
      } else {
        // The ship rolls about its waterline as the sails catch the wind.
        float wind = sin(time * 1.2 + position.y * 0.02);
        float roll = 0.015 * sin(time * 0.82);
        p += vec2(roll * (190. - p.y), roll * p.x + 3. * sin(time));
        p.x += wind * depth * 0.095;
        if (kind == 3.) {
          size = 2.1;
          power *= 0.53;
        }
      }
      p += depth * tilt;
      p *= 900. / (900. - depth * 0.26);
      float visible = smoothstep(u - 0.025, u, progress);
      power *= visible;
      power += 1.6 * exp(-abs(progress - u) * 70.) * (1. - step(1., progress)) * step(stroke.y, time);
      vec3 sea = mix(vec3(0.01, 0.28, 0.36), vec3(0.16, 0.94, 0.88), night);
      vec3 brass = mix(vec3(0.61, 0.25, 0.02), vec3(1., 0.58, 0.18), night);
      vec3 color = mix(sea, brass, gold);
      float alpha = min(1., power * mix(0.65, 0.036, halo));
      light = vec4(color * alpha, alpha);
      gl_Position = vec4(p / vec2(400., -330.), 0., 1.);
      gl_PointSize = max(1.5, (size + spark * 3.) * scale * mix(1., 5., halo));
    }`;

  const fragment = `
    precision mediump float;
    varying vec4 light;
    void main() {
      vec2 uv = gl_PointCoord - 0.5;
      gl_FragColor = light * exp(-16. * dot(uv, uv));
    }`;

  function renderer(art, canvas) {
    const gl = canvas.getContext("webgl", { depth: false, antialias: false });
    if (!gl || gl.isContextLost()) return null;

    const program = gl.createProgram();
    const buffer = gl.createBuffer();

    function dispose() {
      gl.deleteBuffer(buffer);
      gl.deleteProgram(program);
    }

    try {
      for (const [type, source] of [
        [gl.VERTEX_SHADER, vertex],
        [gl.FRAGMENT_SHADER, fragment]
      ]) {
        const shader = gl.createShader(type);
        gl.shaderSource(shader, source);
        gl.compileShader(shader);
        gl.attachShader(program, shader);
        gl.deleteShader(shader);
        if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
          throw new Error(gl.getShaderInfoLog(shader));
        }
      }

      gl.linkProgram(program);
      if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
        throw new Error(gl.getProgramInfoLog(program));
      }
    } catch (error) {
      dispose();
      throw error;
    }

    const points = shipPoints(art);
    gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, points, gl.STATIC_DRAW);

    for (const [name, size, offset] of [
      ["position", 2, 0],
      ["stroke", 4, 8]
    ]) {
      const attribute = gl.getAttribLocation(program, name);
      gl.enableVertexAttribArray(attribute);
      gl.vertexAttribPointer(attribute, size, gl.FLOAT, false, 24, offset);
    }

    gl.enable(gl.BLEND);
    const [time, scale, halo, night, tilt] = ["time", "scale", "halo", "night", "tilt"].map(
      (name) => gl.getUniformLocation(program, name)
    );

    function draw(seconds, x, y) {
      const width = Math.round(art.clientWidth * Math.min(devicePixelRatio, 2));
      if (canvas.width !== width) {
        canvas.width = width;
        canvas.height = Math.round((width * 660) / 800);
        gl.viewport(0, 0, canvas.width, canvas.height);
      }

      const dark = document.body.dataset.mdColorScheme === "slate";
      gl.blendFunc(gl.ONE, dark ? gl.ONE : gl.ONE_MINUS_SRC_ALPHA);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniform1f(time, seconds);
      gl.uniform1f(scale, width / 800);
      gl.uniform1f(night, dark ? 1 : 0);
      gl.uniform2f(tilt, x, y);

      for (const pass of [1, 0]) {
        gl.uniform1f(halo, pass);
        gl.drawArrays(gl.POINTS, 0, points.length / 6);
      }
    }

    return { draw, dispose };
  }

  function mountShip(art) {
    const controls = document.querySelector(".voyage-controls");
    const requested = new URLSearchParams(location.search).get("ship");
    const compare = requested === "svg" || requested === "webgl";
    const modes = controls.querySelectorAll("[data-mode]");
    const pause = controls.querySelector(".voyage-pause");
    const canvas = art.querySelector("canvas");
    const status = controls.querySelector("[role=status]");
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    const abort = new AbortController();
    const options = { signal: abort.signal };
    let gpu, frame, last, elapsed, paused, mode;
    let x = 0,
      y = 0;

    for (const path of art.querySelectorAll(".ship path:not([stroke-dasharray])")) {
      path.setAttribute("pathLength", "1");
    }

    function tick(now) {
      elapsed += Math.min(0.08, (now - last) / 1000);
      last = now;
      gpu.draw(elapsed, x, y);
      frame = requestAnimationFrame(tick);
    }

    function playback(stop) {
      paused = stop;
      cancelAnimationFrame(frame);
      pause.setAttribute("aria-label", paused ? "Play animation" : "Pause animation");
      pause
        .querySelector("path")
        .setAttribute("d", paused ? "M6 3v18l15-9Z" : "M6 4h4v16H6zM14 4h4v16h-4z");

      if (mode === "webgl") {
        gpu.draw(elapsed, x, y);
        if (!paused && !document.hidden) {
          last = performance.now();
          frame = requestAnimationFrame(tick);
        }
      } else {
        art.classList.toggle("paused", paused);
      }
    }

    function start(next, still = false) {
      cancelAnimationFrame(frame);
      mode = next;
      elapsed = still ? 5 : 0;
      art.classList.remove("drawing");
      status.textContent = "";

      if (mode === "webgl") {
        try {
          gpu ??= renderer(art, canvas);
        } catch (error) {
          console.warn(error);
        }

        if (!gpu) {
          mode = "svg";
          if (compare) status.textContent = "WebGL unavailable. Showing SVG + CSS.";
        }
      }

      canvas.hidden = mode !== "webgl";
      if (mode === "svg" && !still) {
        // Flush the old animation before replaying the same set of paths.
        void art.offsetWidth;
        art.classList.add("drawing");
      }
      for (const button of modes) {
        button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
      }
      playback(still);
    }

    //
    // Only explicit preview links expose the renderer switch and diagnostics.
    //
    function select(next) {
      start(next, motion.matches);
      const url = new URL(location.href);
      url.searchParams.set("ship", mode);
      history.replaceState(history.state, "", url);
    }

    if (compare) {
      controls.querySelector('[role="group"]').hidden = false;
      for (const button of modes) {
        button.addEventListener("click", () => select(button.dataset.mode), options);
      }
    }
    controls.querySelector(".voyage-replay").addEventListener("click", () => start(mode), options);
    pause.addEventListener(
      "click",
      () => {
        if (mode === "svg" && paused && !art.classList.contains("drawing")) start(mode);
        else playback(!paused);
      },
      options
    );

    art.addEventListener(
      "animationend",
      (event) => {
        if (event.target.closest(".flags") && mode === "svg") {
          art.classList.remove("drawing");
          playback(true);
        }
      },
      options
    );

    canvas.addEventListener(
      "webglcontextlost",
      (event) => {
        event.preventDefault();
        gpu = null;

        // Keep the finished ship visible until replay. A stale canvas must
        // never interrupt an SVG animation that is already running.
        if (mode !== "webgl") return;
        start("svg", true);
        if (compare) status.textContent = "WebGL interrupted. Showing SVG + CSS.";
      },
      options
    );

    document.addEventListener(
      "pointermove",
      (event) => {
        if (mode !== "webgl" || paused) return;
        x = (event.clientX / innerWidth - 0.5) * 0.55;
        y = (event.clientY / innerHeight - 0.5) * 0.4;
      },
      options
    );
    document.addEventListener("visibilitychange", () => playback(paused), options);
    motion.addEventListener("change", () => start(mode, motion.matches), options);

    const refresh = () => {
      if (paused && mode === "webgl") gpu.draw(elapsed, x, y);
    };
    const size = new ResizeObserver(refresh);
    size.observe(art);
    const palette = new MutationObserver(refresh);
    palette.observe(document.body, { attributes: true, attributeFilter: ["data-md-color-scheme"] });

    controls.hidden = false;
    start(requested === "svg" ? "svg" : "webgl", motion.matches);

    return () => {
      cancelAnimationFrame(frame);
      size.disconnect();
      palette.disconnect();
      abort.abort();
      gpu?.dispose();
    };
  }

  // Keep bookmarks to the guide sections that previously appeared below the artwork.
  const guideAnchors = ["#start-and-operate-your-stack", "#develop-maraudarr"];

  //
  // Zensical replaces the article during instant navigation. Release the old
  // canvas and observers even when navigating away without a full page load.
  //
  let active, teardown;
  document$.subscribe(() => {
    const art = document.querySelector(".voyage-art");
    if (art && guideAnchors.includes(location.hash)) {
      location.replace(new URL(`start-here/${location.hash}`, location.href));
      return;
    }

    if (art === active) return;
    teardown?.();
    active = art;
    teardown = art ? mountShip(art) : undefined;
  });
})();
