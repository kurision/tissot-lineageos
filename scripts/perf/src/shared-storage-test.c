// Shared storage coherence test: upper (FUSE) and lower paths of the same file.
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>
#include <pthread.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/sendfile.h>
static int fails, checks;
#define CK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL %s:%d ", __func__, __LINE__); printf(__VA_ARGS__); printf(" errno=%d\n", errno);} } while (0)
static char U[256], L[256], U2[256];
static void fill(unsigned char *b, size_t n, unsigned s) { for (size_t i=0;i<n;i++) b[i]=(s*131+i*7+(i>>9)) & 0xff; }
static int same(int fd, off_t o, const unsigned char *w, size_t n) {
  unsigned char *r=malloc(n); ssize_t g=pread(fd,r,n,o); int ok=g==(ssize_t)n && !memcmp(r,w,n); free(r); return ok; }
static off_t sz(const char*p){struct stat s; return stat(p,&s)?-1:s.st_size;}
static void basic(void) {
  size_t n=3*1024*1024+123; unsigned char *b=malloc(n); fill(b,n,1); unlink(U);
  int fd=open(U,O_CREAT|O_RDWR|O_TRUNC,0660); CK(fd>=0,"create"); if(fd<0) return;
  CK(write(fd,b,n)==(ssize_t)n,"write"); CK(sz(U)==(off_t)n,"upper size %ld",(long)sz(U)); CK(sz(L)==(off_t)n,"lower size %ld",(long)sz(L));
  int l=open(L,O_RDONLY); CK(l>=0 && same(l,0,b,n),"lower data"); CK(same(fd,0,b,n),"upper data");
  // second open while first is open, read and write through both
  int f2=open(U,O_RDWR); CK(f2>=0,"second open"); fill(b+5000,9000,9);
  CK(pwrite(f2,b+5000,9000,5000)==9000,"pwrite"); CK(same(fd,0,b,n),"first sees second");
  // append
  int fa=open(U,O_WRONLY|O_APPEND); unsigned char t[777]; fill(t,777,5); CK(write(fa,t,777)==777,"append"); CK(sz(U)==(off_t)n+777,"append size"); CK(same(f2,n,t,777),"append data"); close(fa);
  // truncate down and up
  CK(!ftruncate(fd,10000),"trunc"); CK(sz(U)==10000&&sz(L)==10000,"trunc size"); CK(!ftruncate(fd,20000),"grow"); unsigned char z[10000]={0}; CK(same(f2,10000,z,10000),"zeros after grow");
  CK(!fallocate(fd,0,20000,50000),"fallocate"); CK(sz(U)==70000&&sz(L)==70000,"falloc size %ld %ld",(long)sz(U),(long)sz(L));
  // mmap shared write
  unsigned char *m=mmap(0,70000,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0); CK(m!=MAP_FAILED,"mmap"); if(m!=MAP_FAILED){ fill(m,70000,33); CK(!msync(m,70000,MS_SYNC),"msync"); CK(same(f2,0,m,70000),"read after mmap write"); 
    // write whose source is a mapping of the same file
    CK(pwrite(f2,m+8192,8192,0)==8192,"pwrite from mapping"); CK(!memcmp(m,m+8192,8192),"mapping sees pwrite"); munmap(m,70000);} 
  // O_TRUNC
  int ft=open(U,O_RDWR|O_TRUNC); CK(ft>=0&&sz(U)==0&&sz(L)==0,"O_TRUNC"); CK(write(ft,b,4096)==4096,"rewrite"); CK(same(f2,0,b,4096),"other sees rewrite"); close(ft);
  // O_DIRECT
  void *d; posix_memalign(&d,4096,65536); fill(d,65536,77); int fo=open(U,O_RDWR|O_DIRECT); CK(fo>=0,"O_DIRECT open"); if(fo>=0){CK(pwrite(fo,d,65536,0)==65536,"dio write"); CK(same(fd,0,d,65536),"dio seen"); CK(pread(fo,b,65536&~4095,0)<=65536,"dio read"); close(fo);} 
  // sendfile and copy_file_range
  unlink(U2); int o=open(U2,O_CREAT|O_RDWR,0660); off_t off=0; CK(sendfile(o,fd,&off,65536)==65536,"sendfile"); CK(same(o,0,d,65536),"sendfile data"); off_t a=0,c=65536; CK(copy_file_range(fd,&a,o,&c,65536,0)==65536,"cfr"); CK(same(o,65536,d,65536),"cfr data"); CK(sz(U2)==131072,"cfr size"); close(o);
  // rename and unlink while open
  CK(!rename(U2,U),"rename"); CK(sz(U)==131072,"renamed size"); int fr=open(U,O_RDONLY); CK(same(fr,0,d,65536),"renamed data"); unlink(U); CK(same(fr,65536,d,65536),"unlinked data"); close(fr); close(f2); close(fd); close(l); free(b); free(d);
}
static volatile int stop; static void *rd(void*x){ long bad=0,mixed=0,n=0; unsigned char b[4096]; while(!stop){int f=open(U,O_RDONLY); if(f<0){bad++;break;} for(int i=0;i<64;i++){ssize_t g=pread(f,b,4096,(off_t)i*4096); if(g==4096){for(int k=1;k<4096;k++) if(b[k]!=b[0]){mixed++;break;} n++;}} close(f);} printf("%ld of %ld reads met a write and are mixed, as on any file system\n",mixed,n); CK(!bad,"failed reads"); return 0;}
static void race(void){ unsigned char b[4096]; unlink(U); int fd=open(U,O_CREAT|O_RDWR,0660); for(int i=0;i<64;i++){memset(b,1,4096);pwrite(fd,b,4096,(off_t)i*4096);} pthread_t t[4]; for(int i=0;i<4;i++)pthread_create(&t[i],0,rd,0); for(int r=2;r<120;r++) for(int i=0;i<64;i++){memset(b,r,4096); CK(pwrite(fd,b,4096,(off_t)i*4096)==4096,"race write");} stop=1; for(int i=0;i<4;i++)pthread_join(t[i],0); memset(b,119,4096); for(int i=0;i<64;i++) CK(same(fd,(off_t)i*4096,b,4096),"final"); close(fd); unlink(U);}
int main(int c,char**v){ const char*n=c>1?v[1]:"Download"; snprintf(U,256,"/storage/emulated/0/%s/ft-test.bin",n); snprintf(U2,256,"/storage/emulated/0/%s/ft-test2.bin",n); snprintf(L,256,"/data/media/0/%s/ft-test.bin",n);
 for(int i=0;i<20;i++) basic(); race(); printf("%d checks, %d failed\n",checks,fails); return !!fails; }
