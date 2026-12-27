// Green phosphor tube: scanlines, vignette, optional barrel, roll, and power collapse.
layout(location = 0) out vec4 fragColor;

uniform float uTime;
uniform float uBarrel;
uniform float uRoll;
uniform float uPower;
uniform float uFlash;

vec2 barrel(vec2 uv, float amount)
{
	vec2 centered = uv * 2.0 - 1.0;
	float r2 = dot(centered, centered);
	centered *= 1.0 + amount * r2;
	return centered * 0.5 + 0.5;
}

void main()
{
	float power = clamp(uPower, 0.0, 1.0);
	vec2 uv = vUV.st;

	if (uBarrel > 0.001)
		uv = barrel(uv, uBarrel);
	// Raster position after the glass curve, before the picture slips.
	// The blanking bar is part of that raster, so it has to use this y.
	float glassY = uv.y;

	float rollShade = 1.0;
	float rollGlow = 0.0;
	if (uRoll > 0.001)
	{
		// Lost vertical hold: the picture hunts, catches, then slips.
		// A steady wrap would only look like a scroll.
		float t = uTime;
		float cycle = fract(t * 0.21);
		float locked = smoothstep(0.02, 0.07, cycle) * (1.0 - smoothstep(0.36, 0.48, cycle));
		float slip = smoothstep(0.46, 0.60, cycle);
		float coast = slip * (0.2 + 0.8 * smoothstep(0.60, 0.96, cycle));
		float travel = coast * (cycle - 0.46) * 1.65;
		travel += sin(t * 0.63) * 0.028 * (1.0 - locked);
		float shake = (sin(t * 47.0) + 0.6 * sin(t * 79.0)) * 0.0032 * (1.0 - locked);
		float offset = (travel + shake) * uRoll;
		uv.y = fract(uv.y + offset);

		// Vertical blanking bar, curved with the glass, with a torn sync edge.
		float bar = fract(t * 0.145 + travel * 0.4);
		float dist = abs(glassY - bar);
		dist = min(dist, 1.0 - dist);
		float band = 1.0 - smoothstep(0.010, 0.046, dist);
		float edge = 1.0 - smoothstep(0.003, 0.012, abs(dist - 0.018));
		rollShade = 1.0 - band * 0.9 * uRoll;
		rollGlow = edge * 0.42 * uRoll;
		float tear = band * (1.0 - smoothstep(0.0, 0.028, abs(dist - 0.026)));
		uv.x += (0.016 + sin(t * 58.0) * 0.012) * tear * uRoll;
		uv.x += sin(t * 31.0 + glassY * 16.0) * 0.0028 * (1.0 - locked) * uRoll;
	}

	// Collapse toward a horizontal line as the tube powers down.
	float open = max(power, 0.0015);
	uv.y = (uv.y - 0.5) / open + 0.5;

	vec3 color = vec3(0.0);
	if (uv.x >= 0.0 && uv.x <= 1.0 && uv.y >= 0.0 && uv.y <= 1.0)
		color = texture(sTD2DInputs[0], uv).rgb;
	else if (uBarrel > 0.001)
		color = vec3(0.0);

	float luma = dot(color, vec3(0.299, 0.587, 0.114));
	luma = pow(max(luma, 0.0), 0.92);

	// Soft bloom from a few neighbour taps, still on the source image.
	vec2 texel = uTD2DInfos[0].res.xy;
	float bloom = 0.0;
	bloom += texture(sTD2DInputs[0], clamp(uv + vec2(texel.x * 2.0, 0.0), 0.0, 1.0)).g;
	bloom += texture(sTD2DInputs[0], clamp(uv - vec2(texel.x * 2.0, 0.0), 0.0, 1.0)).g;
	bloom += texture(sTD2DInputs[0], clamp(uv + vec2(0.0, texel.y * 2.0), 0.0, 1.0)).g;
	bloom += texture(sTD2DInputs[0], clamp(uv - vec2(0.0, texel.y * 2.0), 0.0, 1.0)).g;
	luma += bloom * 0.045;

	float scan = 0.78 + 0.22 * sin(uv.y * uTDOutputInfo.res.w * 3.14159);
	float grille = 0.92 + 0.08 * sin(uv.x * uTDOutputInfo.res.z * 3.14159);
	float vignette = smoothstep(1.25, 0.35, length((vUV.st - 0.5) * vec2(1.15, 1.35)));
	float noise = fract(sin(dot(vUV.st * uTime, vec2(12.9898, 78.233))) * 43758.5453);
	luma = luma * scan * grille * vignette;
	luma = luma * rollShade + rollGlow;
	luma += (noise - 0.5) * 0.015;
	luma += clamp(uFlash, 0.0, 1.0) * 0.12;
	// Unlit P31 glass stays faintly green. A dead black reads as a flat panel.
	luma += 0.07 * scan * grille * vignette;

	vec3 phosphor = vec3(0.18, 1.0, 0.32) * luma;
	phosphor += vec3(0.55, 1.0, 0.62) * pow(max(luma - 0.75, 0.0), 1.4);

	// A bright line remains while the glass is almost shut, then it dies.
	float line = exp(-pow((vUV.y - 0.5) * 90.0, 2.0));
	float lineAmount = smoothstep(0.18, 0.0, power) * smoothstep(0.0, 0.04, power);
	phosphor += vec3(0.45, 1.0, 0.55) * line * lineAmount * 1.4;
	phosphor *= smoothstep(0.0, 0.03, power);

	fragColor = TDOutputSwizzle(vec4(phosphor, 1.0));
}
