#ifdef __QNX__
#include <sys/neutrino.h>
#else
#include <sys/epoll.h>
#endif
#if defined(__QNX__)
int x = 1;
#else
int x = vector_size();
#endif
#ifndef __QNX__
#include <execinfo.h>
#endif
