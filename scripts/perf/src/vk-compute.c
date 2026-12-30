// vkc DRIVER MODE COUNT LOOPS GROUPS : MODE lists = COUNT command buffers in one submit, one = COUNT dispatches in one command buffer
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "mad.h"
struct mod{uint32_t tag;uint16_t a,b;const char*id,*name,*author;struct{int(*open)(const void*,const char*,void**);}*m;};
struct dev{uint32_t tag,ver;void*mod;uint64_t r[12];void*close;void*enumext;PFN_vkCreateInstance ci;PFN_vkGetInstanceProcAddr gipa;};
#define CK(x) do{VkResult r_=(x);if(r_!=VK_SUCCESS){printf("FAIL %s = %d after %.0f ms\n",#x,r_,now()-T);exit(2);}}while(0)
#define F(n) static PFN_##n n;
#define ALL(X) X(vkEnumeratePhysicalDevices)X(vkGetPhysicalDeviceMemoryProperties)X(vkCreateDevice)X(vkGetDeviceQueue)X(vkCreateBuffer)X(vkGetBufferMemoryRequirements)X(vkAllocateMemory)X(vkBindBufferMemory)X(vkMapMemory)X(vkCreateShaderModule)X(vkCreateDescriptorSetLayout)X(vkCreateDescriptorPool)X(vkAllocateDescriptorSets)X(vkUpdateDescriptorSets)X(vkCreatePipelineLayout)X(vkCreateComputePipelines)X(vkCreateCommandPool)X(vkAllocateCommandBuffers)X(vkBeginCommandBuffer)X(vkEndCommandBuffer)X(vkCmdPipelineBarrier)X(vkCmdBindPipeline)X(vkCmdBindDescriptorSets)X(vkCmdPushConstants)X(vkCmdDispatch)X(vkQueueSubmit)X(vkQueueWaitIdle)
ALL(F)
static double T; static double now(){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1e3+t.tv_nsec/1e6;}
int main(int c,char**v){setvbuf(stdout,0,_IOLBF,0);if(c<6)return 1;T=now();int lists=!strcmp(v[2],"lists");uint32_t N=atoi(v[3]),loops=atoi(v[4]),G=atoi(v[5]);uint64_t sz=G*64ull*4;
 void*h=dlopen(v[1],RTLD_NOW);if(!h){printf("%s\n",dlerror());return 1;}struct mod*m=dlsym(h,"HMI");struct dev*D;if(!m||m->m->open(m,"vk0",(void**)&D)){printf("open failed\n");return 1;}
 VkApplicationInfo ai={VK_STRUCTURE_TYPE_APPLICATION_INFO,.apiVersion=VK_API_VERSION_1_1};VkInstanceCreateInfo ii={VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&ai};VkInstance I;CK(D->ci(&ii,0,&I));
#define L(n) n=(PFN_##n)D->gipa(I,#n);if(!n){printf("missing %s\n",#n);return 1;}
 ALL(L)
 uint32_t one=1;VkPhysicalDevice pd;vkEnumeratePhysicalDevices(I,&one,&pd);VkPhysicalDeviceMemoryProperties mp;vkGetPhysicalDeviceMemoryProperties(pd,&mp);
 float pr=1;VkDeviceQueueCreateInfo qi={VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,.queueCount=1,.pQueuePriorities=&pr};VkDeviceCreateInfo di={VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.queueCreateInfoCount=1,.pQueueCreateInfos=&qi};VkDevice d;CK(vkCreateDevice(pd,&di,0,&d));VkQueue q;vkGetDeviceQueue(d,0,0,&q);
 VkBufferCreateInfo bi={VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=sz,.usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT};VkBuffer b;CK(vkCreateBuffer(d,&bi,0,&b));VkMemoryRequirements r;vkGetBufferMemoryRequirements(d,b,&r);uint32_t t=0;while(!((r.memoryTypeBits>>t&1)&&(mp.memoryTypes[t].propertyFlags&6)==6))if(++t==mp.memoryTypeCount)return 3;
 VkMemoryAllocateInfo ma={VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=r.size,.memoryTypeIndex=t};VkDeviceMemory me;CK(vkAllocateMemory(d,&ma,0,&me));CK(vkBindBufferMemory(d,b,me,0));uint32_t*p;CK(vkMapMemory(d,me,0,sz,0,(void**)&p));memset(p,0,sz);
 VkShaderModuleCreateInfo si={VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,.codeSize=sizeof cs_spv,.pCode=cs_spv};VkShaderModule sm;CK(vkCreateShaderModule(d,&si,0,&sm));
 VkDescriptorSetLayoutBinding lb={0,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,VK_SHADER_STAGE_COMPUTE_BIT};VkDescriptorSetLayoutCreateInfo li={VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,.bindingCount=1,.pBindings=&lb};VkDescriptorSetLayout sl;CK(vkCreateDescriptorSetLayout(d,&li,0,&sl));
 VkDescriptorPoolSize ps={VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1};VkDescriptorPoolCreateInfo pi={VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,.maxSets=1,.poolSizeCount=1,.pPoolSizes=&ps};VkDescriptorPool dp;CK(vkCreateDescriptorPool(d,&pi,0,&dp));VkDescriptorSetAllocateInfo da={VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,.descriptorPool=dp,.descriptorSetCount=1,.pSetLayouts=&sl};VkDescriptorSet ds;CK(vkAllocateDescriptorSets(d,&da,&ds));
 VkDescriptorBufferInfo db={b,0,sz};VkWriteDescriptorSet w={VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,.dstSet=ds,.descriptorCount=1,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,.pBufferInfo=&db};vkUpdateDescriptorSets(d,1,&w,0,0);
 VkPushConstantRange pc={VK_SHADER_STAGE_COMPUTE_BIT,0,8};VkPipelineLayoutCreateInfo pl={VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,.setLayoutCount=1,.pSetLayouts=&sl,.pushConstantRangeCount=1,.pPushConstantRanges=&pc};VkPipelineLayout la;CK(vkCreatePipelineLayout(d,&pl,0,&la));
 VkComputePipelineCreateInfo ci={VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,.stage={VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_COMPUTE_BIT,.module=sm,.pName="main"},.layout=la};VkPipeline pp;CK(vkCreateComputePipelines(d,0,1,&ci,0,&pp));
 VkCommandPoolCreateInfo cp={VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};VkCommandPool po;CK(vkCreateCommandPool(d,&cp,0,&po));uint32_t nb=lists?N:1,per=lists?1:N;VkCommandBuffer*cb=calloc(nb,sizeof*cb);VkCommandBufferAllocateInfo ca={VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,.commandPool=po,.commandBufferCount=nb};CK(vkAllocateCommandBuffers(d,&ca,cb));
 for(uint32_t i=0;i<nb;i++){VkCommandBufferBeginInfo be={VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};CK(vkBeginCommandBuffer(cb[i],&be));vkCmdBindPipeline(cb[i],1,pp);vkCmdBindDescriptorSets(cb[i],1,la,0,1,&ds,0,0);uint32_t k[2]={loops,0};vkCmdPushConstants(cb[i],la,VK_SHADER_STAGE_COMPUTE_BIT,0,8,k);
  for(uint32_t j=0;j<per;j++){vkCmdDispatch(cb[i],G,1,1);VkMemoryBarrier mb={VK_STRUCTURE_TYPE_MEMORY_BARRIER,.srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT,.dstAccessMask=VK_ACCESS_SHADER_READ_BIT|VK_ACCESS_SHADER_WRITE_BIT|VK_ACCESS_HOST_READ_BIT};vkCmdPipelineBarrier(cb[i],VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT|VK_PIPELINE_STAGE_HOST_BIT,0,1,&mb,0,0,0,0);}CK(vkEndCommandBuffer(cb[i]));}
 VkSubmitInfo su={VK_STRUCTURE_TYPE_SUBMIT_INFO,.commandBufferCount=nb,.pCommandBuffers=cb};T=now();CK(vkQueueSubmit(q,1,&su,0));double s=now()-T;CK(vkQueueWaitIdle(q));double e=now()-T;
 uint32_t bad=0,n=G*64;for(uint32_t i=0;i<n;i+=n/4096+1){uint32_t x=i;for(uint32_t k=0;k<loops;k++)x=x*1664525u+1013904223u;bad+=p[i]==0;}
 {double g=G*64.*loops*66/(e/N)/1e6;printf("(%.1f GFLOPS) ",g);}printf("%-5s x%-3u loops %-6u groups %-6u %s (%u wrong) send %.1f ms, total %.0f ms, %.1f ms each\n",v[2],N,loops,G,bad?"FAIL":"ok",bad,s,e,e/N);return !!bad;}
