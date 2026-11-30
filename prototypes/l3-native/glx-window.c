#include <GL/gl.h>
#include <GL/glx.h>
#include <X11/Xlib.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
int main(void) {
 Display *d=XOpenDisplay(NULL);if(!d){fputs("XOpenDisplay failed\n",stderr);return 1;}
 int a[]={GLX_RGBA,GLX_DOUBLEBUFFER,GLX_RED_SIZE,8,GLX_GREEN_SIZE,8,GLX_BLUE_SIZE,8,None};
 XVisualInfo *v=glXChooseVisual(d,DefaultScreen(d),a);if(!v){fputs("no double-buffered RGBA GLX visual\n",stderr);return 1;}
 Window root=RootWindow(d,v->screen);Colormap cmap=XCreateColormap(d,root,v->visual,AllocNone);
 XSetWindowAttributes attr={.colormap=cmap,.event_mask=StructureNotifyMask};
 Window w=XCreateWindow(d,root,0,0,512,320,0,v->depth,InputOutput,v->visual,CWColormap|CWEventMask,&attr);
 XStoreName(d,w,"Lumen GLX color test");XMapWindow(d,w);XSync(d,False);
 GLXContext ctx=glXCreateContext(d,v,NULL,True);
 if(!ctx||!glXMakeCurrent(d,w,ctx)){fputs("glXMakeCurrent failed\n",stderr);return 2;}
 printf("GL_RENDERER=%s\nGL_VERSION=%s\nGLX_DIRECT=%d\n",glGetString(GL_RENDERER),glGetString(GL_VERSION),glXIsDirect(d,ctx));fflush(stdout);
 for(int i=0;i<120;i++){
  if(i==60){XResizeWindow(d,w,640,420);XSync(d,False);}
  float c=i%2?1.f:0.f;
  glClearColor(c,1.f-c,0.f,1.f);glClear(GL_COLOR_BUFFER_BIT);
  unsigned char pixel[4];glReadPixels(20,20,1,1,GL_RGBA,GL_UNSIGNED_BYTE,pixel);
  if(pixel[0]!=(i%2?255:0)||pixel[1]!=(i%2?0:255)||glGetError()!=GL_NO_ERROR){fprintf(stderr,"readback failed %d\n",i);return 3;}
  glXSwapBuffers(d,w);XSync(d,False);usleep(30000);
 }
 glXMakeCurrent(d,None,NULL);glXDestroyContext(d,ctx);XDestroyWindow(d,w);XFreeColormap(d,cmap);XFree(v);XCloseDisplay(d);puts("presented_and_readback=120");return 0;
}
