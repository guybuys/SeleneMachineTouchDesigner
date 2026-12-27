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

void main()
{
	vec2 uv = vUV.st;
	float x = fract(uv.x + uTrig);
	float y0 = sampleAt(x);
	float y1 = sampleAt(fract(x + uTD2DInfos[0].res.x));

	float screenY = 0.5 + clamp(y0, -1.2, 1.2) * 0.38;
	float screenY1 = 0.5 + clamp(y1, -1.2, 1.2) * 0.38;
	float dist = abs(uv.y - screenY);
	// Thicken the beam where the wave moves quickly between neighbouring samples.
	dist = min(dist, abs(uv.y - mix(screenY, screenY1, 0.5)) * 0.92);

	float core = exp(-dist * dist * 18000.0);
	float glow = exp(-dist * dist * 900.0) * 0.45;
	float beam = core + glow;

	float gx = abs(fract(uv.x * 10.0) - 0.5);
	float gy = abs(fract(uv.y * 8.0) - 0.5);
	float grid = (1.0 - smoothstep(0.46, 0.5, max(gx, gy))) * 0.045;
	float axis = (1.0 - smoothstep(0.0, 0.004, abs(uv.y - 0.5))) * 0.08;
	axis += (1.0 - smoothstep(0.0, 0.003, abs(uv.x - 0.5))) * 0.05;

	float luma = clamp(beam + grid + axis, 0.0, 1.6);
	fragColor = TDOutputSwizzle(vec4(vec3(luma), 1.0));
}
