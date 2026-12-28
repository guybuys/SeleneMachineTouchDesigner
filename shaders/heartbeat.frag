// Patient-monitor sweep. The trace stays flat until a kick writes an ECG complex.
layout(location = 0) out vec4 fragColor;

uniform float uHead;
uniform float uFlash;
uniform float uBpm;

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

float boxMask(vec2 p, vec2 center, vec2 halfSize)
{
	vec2 d = abs(p - center) - halfSize;
	return 1.0 - smoothstep(0.0, 1.15, max(d.x, d.y));
}

// ECG paper: five minor divisions inside each major square.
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
	float minor = cell / 5.0;
	float mx = abs(local.x / minor - round(local.x / minor)) * minor;
	float my = abs(local.y / minor - round(local.y / minor)) * minor;
	float fine = max(lineMask(mx, 0.32), lineMask(my, 0.32)) * inside * 0.11;
	float major = max(lineMask(gx, 0.55), lineMask(gy, 0.55)) * inside * 0.28;
	grid = max(fine, major);

	// The sweep beam is the baseline. A second axis stroke doubled the line.
	axis = 0.0;
	// Ticks sat on the baseline and read as beads along the trace.
	ticks = 0.0;
}

float traceY(float xNorm, float y0, float gridH)
{
	float signal = sampleAt(xNorm);
	return y0 + (0.42 + clamp(signal, -0.55, 1.05) * 0.16) * gridH;
}

// Blank the short gap just ahead of the write head, including across the wrap.
float aheadOfHead(float x, float head)
{
	float delta = x - head;
	if (delta < 0.0)
		delta += 1.0;
	return 1.0 - smoothstep(0.0, 0.010, delta);
}

int segMask(int digit)
{
	if (digit == 0) return 63;
	if (digit == 1) return 6;
	if (digit == 2) return 91;
	if (digit == 3) return 79;
	if (digit == 4) return 102;
	if (digit == 5) return 109;
	if (digit == 6) return 125;
	if (digit == 7) return 7;
	if (digit == 8) return 127;
	if (digit == 9) return 111;
	return 64;
}

// Local space: x to the right, y downward, origin at the top-left of the digit.
float sevenSeg(vec2 local, int digit)
{
	int mask = segMask(digit);
	float ink = 0.0;
	float thick = 1.05;
	if ((mask & 1) != 0)
		ink = max(ink, boxMask(local, vec2(6.0, 1.2), vec2(3.6, thick)));
	if ((mask & 2) != 0)
		ink = max(ink, boxMask(local, vec2(10.4, 5.4), vec2(thick, 3.2)));
	if ((mask & 4) != 0)
		ink = max(ink, boxMask(local, vec2(10.4, 14.2), vec2(thick, 3.2)));
	if ((mask & 8) != 0)
		ink = max(ink, boxMask(local, vec2(6.0, 18.4), vec2(3.6, thick)));
	if ((mask & 16) != 0)
		ink = max(ink, boxMask(local, vec2(1.6, 14.2), vec2(thick, 3.2)));
	if ((mask & 32) != 0)
		ink = max(ink, boxMask(local, vec2(1.6, 5.4), vec2(thick, 3.2)));
	if ((mask & 64) != 0)
		ink = max(ink, boxMask(local, vec2(6.0, 9.8), vec2(3.4, thick)));
	return ink;
}

float letterB(vec2 local)
{
	float ink = boxMask(local, vec2(1.5, 9.5), vec2(1.05, 8.2));
	ink = max(ink, boxMask(local, vec2(6.2, 1.4), vec2(3.6, 1.05)));
	ink = max(ink, boxMask(local, vec2(6.2, 9.5), vec2(3.4, 1.05)));
	ink = max(ink, boxMask(local, vec2(6.2, 17.6), vec2(3.6, 1.05)));
	ink = max(ink, boxMask(local, vec2(10.2, 5.4), vec2(1.05, 3.0)));
	ink = max(ink, boxMask(local, vec2(10.2, 13.6), vec2(1.05, 3.0)));
	return ink;
}

float letterP(vec2 local)
{
	float ink = boxMask(local, vec2(1.5, 9.5), vec2(1.05, 8.2));
	ink = max(ink, boxMask(local, vec2(6.2, 1.4), vec2(3.6, 1.05)));
	ink = max(ink, boxMask(local, vec2(6.2, 9.5), vec2(3.4, 1.05)));
	ink = max(ink, boxMask(local, vec2(10.2, 5.4), vec2(1.05, 3.0)));
	return ink;
}

float letterM(vec2 local)
{
	float ink = boxMask(local, vec2(1.5, 9.5), vec2(1.05, 8.2));
	ink = max(ink, boxMask(local, vec2(11.0, 9.5), vec2(1.05, 8.2)));
	ink = max(ink, boxMask(local, vec2(4.2, 4.2), vec2(1.05, 3.4)));
	ink = max(ink, boxMask(local, vec2(8.3, 4.2), vec2(1.05, 3.4)));
	ink = max(ink, boxMask(local, vec2(6.25, 6.6), vec2(1.15, 1.2)));
	return ink;
}

float letterE(vec2 local)
{
	float ink = boxMask(local, vec2(1.5, 9.5), vec2(1.05, 8.2));
	ink = max(ink, boxMask(local, vec2(6.0, 1.4), vec2(3.8, 1.05)));
	ink = max(ink, boxMask(local, vec2(5.6, 9.5), vec2(3.2, 1.05)));
	ink = max(ink, boxMask(local, vec2(6.0, 17.6), vec2(3.8, 1.05)));
	return ink;
}

float letterC(vec2 local)
{
	float ink = boxMask(local, vec2(1.5, 9.5), vec2(1.05, 8.2));
	ink = max(ink, boxMask(local, vec2(6.0, 1.4), vec2(3.8, 1.05)));
	ink = max(ink, boxMask(local, vec2(6.0, 17.6), vec2(3.8, 1.05)));
	return ink;
}

float letterG(vec2 local)
{
	float ink = letterC(local);
	ink = max(ink, boxMask(local, vec2(10.2, 13.6), vec2(1.05, 3.0)));
	ink = max(ink, boxMask(local, vec2(7.4, 10.6), vec2(2.6, 1.05)));
	return ink;
}

float readout(vec2 pixel, vec4 frame)
{
	float x0 = frame.x;
	float y0 = frame.y;
	float gridW = frame.z;
	float gridH = frame.w;
	float top = y0 + gridH - 22.0;
	float ink = 0.0;

	// Lead label, same corner language as a bedside monitor.
	vec2 ecg = vec2(pixel.x - (x0 + 16.0), top - pixel.y);
	ink = max(ink, letterE(ecg));
	ink = max(ink, letterC(ecg - vec2(16.0, 0.0)));
	ink = max(ink, letterG(ecg - vec2(32.0, 0.0)));

	int bpm = int(floor(uBpm + 0.5));
	int show = (uBpm >= 30.0 && uBpm <= 220.0) ? 1 : 0;
	int hundreds = bpm / 100;
	int tens = (bpm / 10) % 10;
	int ones = bpm % 10;
	float right = x0 + gridW - 16.0;
	float digitW = 15.0;
	// Keep the number clear of the BPM letters.
	float onesX = right - 68.0;

	if (show == 0)
	{
		ink = max(ink, sevenSeg(vec2(pixel.x - (onesX - digitW), top - pixel.y), 10));
		ink = max(ink, sevenSeg(vec2(pixel.x - onesX, top - pixel.y), 10));
	}
	else
	{
		if (hundreds > 0)
			ink = max(ink, sevenSeg(vec2(pixel.x - (onesX - digitW * 2.0), top - pixel.y), hundreds));
		if (hundreds > 0 || tens > 0)
			ink = max(ink, sevenSeg(vec2(pixel.x - (onesX - digitW), top - pixel.y), tens));
		ink = max(ink, sevenSeg(vec2(pixel.x - onesX, top - pixel.y), ones));
	}

	vec2 bpmOrigin = vec2(right - 46.0, top);
	ink = max(ink, letterB(vec2(pixel.x - bpmOrigin.x, top - pixel.y)));
	ink = max(ink, letterP(vec2(pixel.x - (bpmOrigin.x + 15.0), top - pixel.y)));
	ink = max(ink, letterM(vec2(pixel.x - (bpmOrigin.x + 30.0), top - pixel.y)));
	return ink;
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
	float label = readout(pixel, frame) * 0.42;
	float luma = clamp(grid + axis + ticks + beam + headDot + label + flash, 0.0, 0.72);
	fragColor = TDOutputSwizzle(vec4(vec3(luma), 1.0));
}
