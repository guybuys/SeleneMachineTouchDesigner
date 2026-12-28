// Patient-monitor sweep. The trace stays flat until a kick writes a deflection.
layout(location = 0) out vec4 fragColor;

uniform float uHead;
uniform float uFlash;

float sampleAt(float x)
{
	float width = max(uTD2DInfos[0].res.z, 2.0);
	float u = (clamp(x, 0.0, 1.0) * (width - 1.0) + 0.5) / width;
	return texture(sTD2DInputs[0], vec2(u, 0.5)).r;
}

float lineMask(float distPx, float halfWidth)
{
	return 1.0 - smoothstep(halfWidth, halfWidth + 1.25, distPx);
}

float segmentDist(vec2 p, vec2 a, vec2 b)
{
	vec2 pa = p - a;
	vec2 ba = b - a;
	float h = clamp(dot(pa, ba) / max(dot(ba, ba), 0.0001), 0.0, 1.0);
	return length(pa - ba * h);
}

void graticule(vec2 pixel, vec2 res, out float grid, out float axis, out float ticks, out vec4 frame)
{
	float cell = res.y / 8.0;
	float gridW = cell * 10.0;
	float gridH = cell * 8.0;
	float x0 = (res.x - gridW) * 0.5;
	float y0 = (res.y - gridH) * 0.5;
	frame = vec4(x0, y0, gridW, gridH);

	vec2 local = pixel - vec2(x0, y0);
	float inside = step(-0.6, local.x) * step(local.x, gridW + 0.6) * step(-0.6, local.y) * step(local.y, gridH + 0.6);
	float gx = abs(local.x / cell - round(local.x / cell)) * cell;
	float gy = abs(local.y / cell - round(local.y / cell)) * cell;
	grid = max(lineMask(gx, 0.55), lineMask(gy, 0.55)) * inside * 0.30;

	float cx = x0 + gridW * 0.5;
	float cy = y0 + gridH * 0.42;
	// The sweep beam is the baseline. A second axis stroke doubled the line.
	axis = 0.0;

	// Ticks sat on the baseline and read as beads along the trace.
	ticks = 0.0;
}

float traceY(float xNorm, float y0, float gridH)
{
	float signal = sampleAt(xNorm);
	return y0 + (0.42 + clamp(signal, -0.35, 1.05) * 0.11) * gridH;
}

// Blank the short gap just ahead of the write head, including across the wrap.
float aheadOfHead(float x, float head)
{
	float delta = x - head;
	if (delta < 0.0)
		delta += 1.0;
	return 1.0 - smoothstep(0.0, 0.010, delta);
}

void main()
{
	vec2 res = uTDOutputInfo.res.zw;
	vec2 pixel = vUV.st * res;
	float head = clamp(uHead, 0.0, 1.0);

	float grid;
	float axis;
	float ticks;
	vec4 frame;
	graticule(pixel, res, grid, axis, ticks, frame);

	float x0 = frame.x;
	float y0 = frame.y;
	float gridW = frame.z;
	float gridH = frame.w;
	float xL = (pixel.x - 1.0 - x0) / gridW;
	float xC = (pixel.x - x0) / gridW;
	float xR = (pixel.x + 1.0 - x0) / gridW;
	vec2 a = vec2(pixel.x - 1.0, traceY(xL, y0, gridH));
	vec2 b = vec2(pixel.x, traceY(xC, y0, gridH));
	vec2 c = vec2(pixel.x + 1.0, traceY(xR, y0, gridH));
	float dist = min(segmentDist(pixel, a, b), segmentDist(pixel, b, c));
	float inWave = step(x0, pixel.x) * step(pixel.x, x0 + gridW);
	float visible = 1.0 - aheadOfHead(clamp(xC, 0.0, 1.0), head);

	float core = exp(-0.5 * dist * dist / (1.15 * 1.15));
	float halo = exp(-0.5 * dist * dist / (2.1 * 2.1));
	float beam = (core * 0.68 + halo * 0.03) * visible * inWave;

	// Small bright point at the write head, on the trace itself.
	float headX = x0 + head * gridW;
	float headY = traceY(head, y0, gridH);
	float headDist = length(pixel - vec2(headX, headY));
	float headDot = exp(-0.5 * headDist * headDist / (1.25 * 1.25)) * inWave * 0.10;

	float flash = clamp(uFlash, 0.0, 1.0) * 0.08;
	float luma = clamp(grid + axis + ticks + beam + headDot + flash, 0.0, 0.70);
	fragColor = TDOutputSwizzle(vec4(vec3(luma), 1.0));
}
