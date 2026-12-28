// Oscilloscope beam. Input 0 is a CHOP to TOP: one row of samples in red.
layout(location = 0) out vec4 fragColor;

uniform float uTrig;
uniform float uGain;

float sampleAt(float x)
{
	float width = max(uTD2DInfos[0].res.z, 2.0);
	float u = (clamp(x, 0.0, 1.0) * (width - 1.0) + 0.5) / width;
	float gain = uGain == 0.0 ? 1.0 : uGain;
	return texture(sTD2DInputs[0], vec2(u, 0.5)).r * gain;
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

// Square 10 by 8 cells, centered, with five minor ticks on each axis.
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
	grid = max(lineMask(gx, 0.55), lineMask(gy, 0.55)) * inside * 0.34;

	float cx = x0 + gridW * 0.5;
	float cy = y0 + gridH * 0.5;
	axis = max(
		lineMask(abs(pixel.y - cy), 0.75),
		lineMask(abs(pixel.x - cx), 0.75)
	) * inside * 0.42;

	float minor = cell / 5.0;
	float divX = round(local.x / minor);
	float divY = round(local.y / minor);
	float tickX = abs(local.x - divX * minor);
	float tickY = abs(local.y - divY * minor);
	float halfX = mod(divX, 5.0) < 0.5 ? 7.0 : 3.6;
	float halfY = mod(divY, 5.0) < 0.5 ? 7.0 : 3.6;
	ticks = lineMask(tickX, 0.6) * lineMask(abs(pixel.y - cy), halfX);
	ticks = max(ticks, lineMask(tickY, 0.6) * lineMask(abs(pixel.x - cx), halfY));
	ticks *= inside * 0.48;
}

float waveY(float xNorm, float y0, float gridH)
{
	float level = sampleAt(fract(xNorm + uTrig));
	return y0 + (0.5 + clamp(level, -1.05, 1.05) * 0.40) * gridH;
}

void main()
{
	vec2 res = uTDOutputInfo.res.zw;
	vec2 pixel = vUV.st * res;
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
	vec2 a = vec2(pixel.x - 1.0, waveY(xL, y0, gridH));
	vec2 b = vec2(pixel.x, waveY(xC, y0, gridH));
	vec2 c = vec2(pixel.x + 1.0, waveY(xR, y0, gridH));
	float dist = min(segmentDist(pixel, a, b), segmentDist(pixel, b, c));
	float inWave = step(x0, pixel.x) * step(pixel.x, x0 + gridW);

	// Wide soft beam. A thin core reads as a hard vector line on the tube.
	float core = exp(-0.5 * dist * dist / (2.15 * 2.15));
	float halo = exp(-0.5 * dist * dist / (6.4 * 6.4));
	float beam = (core * 0.30 + halo * 0.13) * inWave;

	float luma = clamp(grid + axis + ticks + beam, 0.0, 0.70);
	fragColor = TDOutputSwizzle(vec4(vec3(luma), 1.0));
}
