#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>
static double now(){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1e6+t.tv_nsec/1e3;}
static int c(const void*a,const void*b){double x=*(double*)a-*(double*)b;return x<0?-1:x>0;}
int main(int n,char**v){int fd=open("/dev/block/mmcblk0",O_RDONLY|O_DIRECT);void*b;posix_memalign(&b,4096,4096);static double w[40000];long long s=lseek(fd,0,SEEK_END)/4096;unsigned r=now();int k=0;double T=now();while(now()-T<3e6&&k<40000){long long o=(((long long)rand_r(&r)<<20)^rand_r(&r))%s;double t=now();if(pread(fd,b,4096,o*4096)!=4096)return 1;w[k++]=now()-t;}T=now()-T;qsort(w,k,8,c);printf("4K read %5.0f/s  median %.0f us  99%% %.0f us  longest %.1f ms\n",k/T*1e6,w[k/2],w[k*99/100],w[k-1]/1e3);}
