#version 330 core

in vec3 vNormal;
in vec2 vTexCoord;

out vec4 FragColor;

uniform sampler2D uTexture;
uniform int uUseTexture;
uniform int uUseLighting;
uniform vec4 uSolidColor;
uniform vec3 uLightDir;

void main() {
    vec4 baseColor = (uUseTexture == 1) ? texture(uTexture, vTexCoord) : uSolidColor;
    if (uUseLighting == 1) {
        vec3 n = normalize(vNormal);
        float diff = abs(dot(n, normalize(uLightDir)));
        float shade = 0.45 + 0.55 * diff;
        FragColor = vec4(baseColor.rgb * shade, baseColor.a);
    } else {
        FragColor = baseColor;
    }
}
