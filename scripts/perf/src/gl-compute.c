#include <EGL/egl.h>
#include <GLES3/gl31.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
static double now(){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1e3+t.tv_nsec/1e6;}
static const char*S="#version 310 es\nprecision highp float;precision highp int;\nlayout(local_size_x=64) in;layout(std430,binding=0) buffer B{uint d[];};uniform uint n;\nvoid main(){ uint i=gl_GlobalInvocationID.x; vec4 a=vec4(i)*1e-6, b=a+0.5; for(uint k=0u;k<n;k++){ a=a*b+0.25; b=b*a+0.125; a=a*b+0.25; b=b*a+0.125; a=a*b+0.25; b=b*a+0.125; a=a*b+0.25; b=b*a+0.125; a=fract(a); b=fract(b);} d[i]+=floatBitsToUint(dot(a,b))|1u; }";
int main(int c,char**v){int N=atoi(v[1]),l=atoi(v[2]),G=atoi(v[3]);EGLDisplay d=eglGetDisplay(0);eglInitialize(d,0,0);EGLint a[]={EGL_RENDERABLE_TYPE,EGL_OPENGL_ES3_BIT,EGL_SURFACE_TYPE,EGL_PBUFFER_BIT,EGL_NONE},n;EGLConfig f;eglChooseConfig(d,a,&f,1,&n);EGLint ca[]={EGL_CONTEXT_MAJOR_VERSION,3,EGL_CONTEXT_MINOR_VERSION,1,EGL_NONE},pa[]={EGL_WIDTH,8,EGL_HEIGHT,8,EGL_NONE};EGLContext x=eglCreateContext(d,f,0,ca);EGLSurface s=eglCreatePbufferSurface(d,f,pa);if(!eglMakeCurrent(d,s,s,x)){printf("egl %x\n",eglGetError());return 1;}
GLuint sh=glCreateShader(GL_COMPUTE_SHADER),p=glCreateProgram(),b;glShaderSource(sh,1,&S,0);glCompileShader(sh);glAttachShader(p,sh);glLinkProgram(p);GLint ok;glGetProgramiv(p,GL_LINK_STATUS,&ok);if(!ok){char L[999];glGetShaderInfoLog(sh,999,0,L);puts(L);return 1;}glUseProgram(p);glUniform1ui(glGetUniformLocation(p,"n"),l);glGenBuffers(1,&b);glBindBufferBase(GL_SHADER_STORAGE_BUFFER,0,b);void*z=calloc(1,G*256);glBufferData(GL_SHADER_STORAGE_BUFFER,G*256,z,GL_DYNAMIC_COPY);glDispatchCompute(1,1,1);glFinish();
double t=now();for(int i=0;i<N;i++){glDispatchCompute(G,1,1);glMemoryBarrier(GL_SHADER_STORAGE_BARRIER_BIT);}glFinish();t=now()-t;printf("GL    x%-3d loops %-6d groups %-6d %s total %.0f ms, %.1f ms each, %.1f GFLOPS\n",N,l,G,glGetString(GL_VERSION),t,t/N,G*64.*l*66/(t/N)/1e6);}
