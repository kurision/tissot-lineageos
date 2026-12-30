#define _GNU_SOURCE
#include <fcntl.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>
static int fd,bs,stop;static long long span;static double now(){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec/1e9;}
static void*w(void*a){unsigned s=(unsigned)(long)a*7919+now();void*b;posix_memalign(&b,4096,bs);long n=0;while(!stop){long long o=(((long long)rand_r(&s)<<20)^rand_r(&s))%(span/bs)*bs;if(pread(fd,b,bs,o)!=bs){perror("read");break;}n++;}return(void*)n;}
int main(int c,char**v){fd=open(v[1],O_RDONLY|O_DIRECT);span=lseek(fd,0,SEEK_END);int bss[]={4096,16384,131072};for(int k=0;k<3;k++)for(int t=1;t<=16;t*=4){bs=bss[k];stop=0;pthread_t p[16];double s=now();for(long i=0;i<t;i++)pthread_create(p+i,0,w,(void*)i);usleep(1500000);stop=1;long n=0;for(int i=0;i<t;i++){void*r;pthread_join(p[i],&r);n+=(long)r;}s=now()-s;printf("random read %3dK x%-2d: %6.0f/s %6.1f MB/s\n",bs>>10,t,n/s,n/s*bs/1e6);}}
