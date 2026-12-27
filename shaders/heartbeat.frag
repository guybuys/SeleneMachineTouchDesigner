// Scrolling hospital-monitor trace. Kick triggers restart the QRS complex.
layout(location = 0) out vec4 fragColor;

uniform float uTime;
uniform float uBeatAge;
uniform float uPeriod;
uniform float uFlash;

float ecg(float phase)
{
	// phase is 0..1 within one beat. A compact P-QRS-T shape.
	float p = exp(-pow((phase - 0.16) * 28.0, 2.0)) * 0.18;
	float q = -exp(-pow((phase - 0.30) * 70.0, 2.0)) * 0.16;
	float r = exp(-pow((phase - 0.34) * 55.0, 2.0)) * 1.0;
	float s = -exp(-pow((phase - 0.38) * 60.0, 2.0)) * 0.28;
	float t = exp(-pow((phase - 0.58) * 16.0, 2.0)) * 0.28;
	return p + q + r + s + t;
}

void main()
{
	vec2 uv = vUV.st;
	float period = max(uPeriod, 0.28);

	// The write head travels left to right. Older beats stay on the left and fade.
	float head = fract(uTime / period);
	float age = head - uv.x;
	if (age < 0.0)
		age += 1.0;

	float beatPhase = fract((uBeatAge - age * period) / period);
	// Before the first kick, free-run from the clock so the monitor is never blank.
	if (uBeatAge > 30.0)
		beatPhase = fract((uTime - age * period) / period);

	float signal = ecg(beatPhase);
	float screenY = 0.42 + signal * 0.28;
	float dist = abs(uv.y - screenY);
	float core = exp(-dist * dist * 22000.0);
	float glow = exp(-dist * dist * 1100.0) * 0.4;
	float fade = smoothstep(1.0, 0.08, age);
	float beam = (core + glow) * fade;

	// Fresh ink at the write head.
	float headLine = (1.0 - smoothstep(0.0, 0.008, abs(uv.x - head))) * 0.12;

	float gx = abs(fract(uv.x * 16.0) - 0.5);
	float gy = abs(fract(uv.y * 10.0) - 0.5);
	float grid = (1.0 - smoothstep(0.47, 0.5, max(gx, gy))) * 0.05;
	float baseline = (1.0 - smoothstep(0.0, 0.0035, abs(uv.y - 0.42))) * 0.06;

	float flash = clamp(uFlash, 0.0, 1.0) * 0.18;
	float luma = clamp(beam + headLine + grid + baseline + flash, 0.0, 1.7);
	fragColor = TDOutputSwizzle(vec4(vec3(luma), 1.0));
}
