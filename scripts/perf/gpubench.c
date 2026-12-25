/* Small off-screen GLES 3 benchmark for the Adreno 506. No vsync, 1080x1920. */
#include <EGL/egl.h>
#include <GLES3/gl3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define W 1080
#define H 1920

static double now(void)
{
	struct timespec t;

	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec + t.tv_nsec / 1e9;
}

static GLuint sh(GLenum type, const char *src)
{
	GLuint s = glCreateShader(type);
	GLint ok;
	char log[512];

	glShaderSource(s, 1, &src, NULL);
	glCompileShader(s);
	glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
	if (!ok) {
		glGetShaderInfoLog(s, sizeof(log), NULL, log);
		fprintf(stderr, "shader: %s\n", log);
		exit(1);
	}
	return s;
}

static GLuint prog(const char *vs, const char *fs)
{
	GLuint p = glCreateProgram();
	GLint ok;

	glAttachShader(p, sh(GL_VERTEX_SHADER, vs));
	glAttachShader(p, sh(GL_FRAGMENT_SHADER, fs));
	glLinkProgram(p);
	glGetProgramiv(p, GL_LINK_STATUS, &ok);
	if (!ok) {
		fprintf(stderr, "link failed\n");
		exit(1);
	}
	return p;
}

static const char *vs_full =
	"#version 300 es\nout vec2 uv;\n"
	"void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p;"
	"gl_Position=vec4(p*2.0-1.0,0,1);}";
static const char *fs_fill =
	"#version 300 es\nprecision mediump float;out vec4 c;uniform float t;"
	"void main(){c=vec4(t,0.5,0.25,0.1);}";
static const char *fs_alu =
	"#version 300 es\nprecision highp float;in vec2 uv;out vec4 c;uniform float t;"
	"void main(){vec4 a=vec4(uv,t,1.0);for(int i=0;i<64;i++)a=a*a.yzwx+vec4(0.31,-0.27,0.13,-0.19);"
	"c=clamp(abs(a),0.05,1.0);}";
static const char *fs_tex =
	"#version 300 es\nprecision mediump float;in highp vec2 uv;out vec4 c;uniform highp float t;"
	"uniform sampler2D s;void main(){c=(texture(s,uv+t)+texture(s,uv*1.3-t)+"
	"texture(s,uv.yx+t)+texture(s,uv.yx*0.7))*0.25;c.a=0.1;}";
static const char *vs_geo =
	"#version 300 es\nlayout(location=0)in vec2 p;uniform float t;out vec3 k;"
	"void main(){float z=sin(p.x*9.0+t)*cos(p.y*7.0);k=vec3(p,z)*0.5+0.5;"
	"gl_Position=vec4(p*0.9,z*0.5,1);}";
static const char *fs_geo =
	"#version 300 es\nprecision mediump float;in vec3 k;out vec4 c;void main(){c=vec4(k,1);}";

enum { FILL, ALU, TEX, GEO };

static void run(const char *name, int kind, GLuint p, int draws, int idx,
		double secs, const char *unit, double per_frame)
{
	GLint loc = glGetUniformLocation(p, "t");
	unsigned char px[4];
	double start, end, f0, worst = 0;
	int frames = 0;

	glUseProgram(p);
	if (kind == FILL || kind == TEX)
		glEnable(GL_BLEND);
	else
		glDisable(GL_BLEND);
	glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);

	/* The first frame compiles the shader; leave it out. */
	for (int warm = 1; warm >= 0; warm--) {
		start = now();
		do {
			f0 = now();
			glClearColor(0, 0, 0, 1);
			glClear(GL_COLOR_BUFFER_BIT);
			for (int i = 0; i < draws; i++) {
				glUniform1f(loc, (float)((frames + i) % 97) / 97.0f);
				if (kind == GEO)
					glDrawElements(GL_TRIANGLES, idx, GL_UNSIGNED_INT, 0);
				else
					glDrawArrays(GL_TRIANGLES, 0, 3);
			}
			glFinish();
			end = now();
			if (!warm) {
				frames++;
				if (end - f0 > worst)
					worst = end - f0;
			}
		} while (end - start < (warm ? 0.3 : secs));
	}
	glReadPixels(W / 2, H / 2, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, px);
	if (glGetError() || !(px[0] | px[1] | px[2])) {
		printf("GPU %s FAILED\n", name);
		exit(1);
	}
	printf("GPU %s %.1f fps %.1f %s worst_ms %.1f\n", name,
	       frames / (end - start), frames * per_frame / (end - start) / 1e6,
	       unit, worst * 1000);
	fflush(stdout);
}

int main(int argc, char **argv)
{
	static const EGLint ca[] = { EGL_SURFACE_TYPE, EGL_PBUFFER_BIT,
		EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT, EGL_RED_SIZE, 8,
		EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_NONE };
	static const EGLint pa[] = { EGL_WIDTH, 16, EGL_HEIGHT, 16, EGL_NONE };
	static const EGLint xa[] = { EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE };
	const int n = 256;
	double secs = argc > 1 ? atof(argv[1]) : 5, sustain = argc > 2 ? atof(argv[2]) : 20;
	EGLDisplay d = eglGetDisplay(EGL_DEFAULT_DISPLAY);
	EGLConfig cfg;
	EGLint nc;
	EGLSurface s;
	GLuint fbo, rt, tex, vbo, ibo, *ix, alu;
	unsigned char *img;
	float *v;
	int k = 0;

	if (!eglInitialize(d, NULL, NULL) || !eglChooseConfig(d, ca, &cfg, 1, &nc) || !nc)
		return fprintf(stderr, "EGL init failed\n"), 1;
	s = eglCreatePbufferSurface(d, cfg, pa);
	if (!eglMakeCurrent(d, s, s, eglCreateContext(d, cfg, EGL_NO_CONTEXT, xa)))
		return fprintf(stderr, "EGL context failed\n"), 1;
	printf("GPU renderer %s\n", glGetString(GL_RENDERER));

	glGenTextures(1, &rt);
	glBindTexture(GL_TEXTURE_2D, rt);
	glTexStorage2D(GL_TEXTURE_2D, 1, GL_RGBA8, W, H);
	glGenFramebuffers(1, &fbo);
	glBindFramebuffer(GL_FRAMEBUFFER, fbo);
	glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, rt, 0);
	if (glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE)
		return fprintf(stderr, "framebuffer incomplete\n"), 1;
	glViewport(0, 0, W, H);

	img = malloc(1024 * 1024 * 4);
	for (int i = 0; i < 1024 * 1024 * 4; i++)
		img[i] = (i * 2654435761u) >> 24 | 32;
	glGenTextures(1, &tex);
	glBindTexture(GL_TEXTURE_2D, tex);
	glTexStorage2D(GL_TEXTURE_2D, 11, GL_RGBA8, 1024, 1024);
	glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, 1024, 1024, GL_RGBA, GL_UNSIGNED_BYTE, img);
	glGenerateMipmap(GL_TEXTURE_2D);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_NEAREST);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT);

	v = malloc((n + 1) * (n + 1) * 8);
	ix = malloc(n * n * 6 * 4);
	for (int y = 0; y <= n; y++)
		for (int x = 0; x <= n; x++) {
			v[(y * (n + 1) + x) * 2] = 2.0f * x / n - 1;
			v[(y * (n + 1) + x) * 2 + 1] = 2.0f * y / n - 1;
		}
	for (int y = 0; y < n; y++)
		for (int x = 0; x < n; x++) {
			GLuint a = y * (n + 1) + x, b = a + n + 1;

			ix[k++] = a; ix[k++] = b; ix[k++] = a + 1;
			ix[k++] = a + 1; ix[k++] = b; ix[k++] = b + 1;
		}
	glGenBuffers(1, &vbo);
	glBindBuffer(GL_ARRAY_BUFFER, vbo);
	glBufferData(GL_ARRAY_BUFFER, (n + 1) * (n + 1) * 8, v, GL_STATIC_DRAW);
	glGenBuffers(1, &ibo);
	glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, ibo);
	glBufferData(GL_ELEMENT_ARRAY_BUFFER, k * 4, ix, GL_STATIC_DRAW);
	glVertexAttribPointer(0, 2, GL_FLOAT, 0, 0, 0);
	glEnableVertexAttribArray(0);

	alu = prog(vs_full, fs_alu);
	run("fill", FILL, prog(vs_full, fs_fill), 40, 0, secs, "Mpix/s", 40.0 * W * H);
	run("shader", ALU, alu, 1, 0, secs, "Mpix/s", 1.0 * W * H);
	run("texture", TEX, prog(vs_full, fs_tex), 10, 0, secs, "Mtex/s", 40.0 * W * H);
	run("triangles", GEO, prog(vs_geo, fs_geo), 8, k, secs, "Mtri/s", 8.0 * k / 3);
	/* Repeats show whether the GPU slows down as it warms up. */
	for (double t = 0; t < sustain; t += 5)
		run("sustained_shader", ALU, alu, 1, 0, 5, "Mpix/s", 1.0 * W * H);
	return 0;
}
