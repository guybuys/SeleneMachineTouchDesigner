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
		uv = barrel(uv, 0.22 * uBarrel);

	if (uRoll > 0.001)
	{
		float slip = fract(uTime * 0.35) * uRoll;
		uv.y = fract(uv.y + slip);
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
	luma += (noise - 0.5) * 0.015;
	luma += clamp(uFlash, 0.0, 1.0) * 0.12;

	vec3 phosphor = vec3(0.18, 1.0, 0.32) * luma;
	phosphor += vec3(0.55, 1.0, 0.62) * pow(max(luma - 0.75, 0.0), 1.4);

	// A bright line remains while the glass is almost shut, then it dies.
	float line = exp(-pow((vUV.y - 0.5) * 90.0, 2.0));
	float lineAmount = smoothstep(0.18, 0.0, power) * smoothstep(0.0, 0.04, power);
	phosphor += vec3(0.45, 1.0, 0.55) * line * lineAmount * 1.4;
	phosphor *= smoothstep(0.0, 0.03, power);

	fragColor = TDOutputSwizzle(vec4(phosphor, 1.0));
}
