using System;
using System.IO;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using System.Windows.Interop;
using System.Windows.Controls;
using System.Diagnostics;
using System.Runtime.InteropServices;
using F=System.Windows.Forms;
using System.Globalization;

class Holo:FrameworkElement {
 const double cx=947,cy=409;
 const double pi=Math.PI;
 static SolidColorBrush Ink(string s){var b=new SolidColorBrush((Color)ColorConverter.ConvertFromString("#"+s));b.Freeze();return b;}
 static Brush ice=Ink("B6FAFF"),cyan=Ink("15EAFF"),blue=Ink("48A8FA"),amber=Ink("FFD588"),white=Ink("FFFFFF");
 static Brush Halo(Color c){var b=new RadialGradientBrush();b.GradientStops.Add(new GradientStop(c,0));c.A=80;b.GradientStops.Add(new GradientStop(c,.28));c.A=0;b.GradientStops.Add(new GradientStop(c,1));b.Freeze();return b;}
 static Brush glow=Halo(Color.FromRgb(0,217,255)),gold=Halo(Color.FromRgb(255,154,39));
 static Pen pen(Brush c,double w){var p=new Pen(c,w);p.Freeze();return p;}
 static Pen thin=pen(cyan,1),bright=pen(ice,1.5),hot=pen(white,2),warm=pen(amber,1.6),baseLine=pen(cyan,3);
 static BitmapSource picture;
 public double t;
 public Holo(){
  Width=1672;Height=941;
  if(picture==null)using(var s=typeof(Holo).Assembly.GetManifestResourceStream("bg")){
   var b=new BitmapImage();b.BeginInit();b.CacheOption=BitmapCacheOption.OnLoad;b.StreamSource=s;b.EndInit();b.Freeze();picture=b;
  }
 }
 static Point At(double r,double angle){return new Point(cx+Math.Cos(angle)*r,cy+Math.Sin(angle)*r);}
 static void light(DrawingContext d,Point p,double r,bool orange){
  d.DrawEllipse(orange?gold:glow,null,p,r,r);
  d.DrawEllipse(orange?amber:white,null,p,r*.125,r*.125);
 }
 static void arc(DrawingContext d,double r,double phase,double span,Pen p){
  var g=new StreamGeometry();using(var m=g.Open()){
   m.BeginFigure(At(r,phase),false,false);
   m.ArcTo(At(r,phase+span),new Size(r,r),0,false,SweepDirection.Clockwise,true,false);
  }g.Freeze();d.DrawGeometry(null,p,g);
 }
 void runner(DrawingContext d,double r,double angle,double span,bool orange){
  for(int i=0;i<7;i++){d.PushOpacity(.08+.13*i);arc(d,r,angle-span*(7-i)/7,span/7+.0004,orange?warm:bright);d.Pop();}
  light(d,At(r,angle),orange?14:18,orange);
 }
 protected override void OnRender(DrawingContext d){
  d.DrawImage(picture,new Rect(0,0,1672,941));
  double a=t*2*pi/16;
  d.PushOpacity(.105+.065*Math.Sin(2*a));d.DrawEllipse(glow,null,new Point(cx,cy),333,333);d.Pop();
  // Independent calibrated tracks drawn on the original instrument.
  d.PushOpacity(.66);
  for(int k=0;k<3;k++){
   double u=a+2*k*pi/3;
   for(int j=0;j<16;j++)arc(d,301,u+.027*j,.017,j%4==0?hot:thin);
   arc(d,306,u+.006,.42,thin);
   arc(d,413,-a+.52+2*k*pi/3,.32,bright);
  }d.Pop();
  runner(d,289,2*a,.59,false);runner(d,289,2*a+pi,.46,false);
  runner(d,390,a+.76,.45,true);runner(d,463,2*a+2,.28,false);
  d.PushOpacity(.58);runner(d,344,3*a,.24,false);d.Pop();
  // Freely oscillating strands centered on the horizontal audio trace.
  for(int k=0;k<7;k++){
   var path=new StreamGeometry();
   using(var m=path.Open()){
    for(int x=0;x<=1672;x+=4){
     double z=x-cx,env=Math.Exp(-z*z/62000);
     double side=Math.Exp(-Math.Pow((Math.Abs(z)-555)/150,2));
     double amp=2+(53*env+22*side+7)*(.65+.35*Math.Cos(4*a+.007*x));
     double q=Math.Sin(.025*z-6*a+k*.29)+.31*Math.Cos(.043*z+4*a+k*.46);
     Point pt=new Point(x,420+amp*q*Math.Min(1,Math.Min(x,1672-x)/180.0));
     if(x==0)m.BeginFigure(pt,false,false);else m.LineTo(pt,true,true);
    }
   }path.Freeze();
   d.PushOpacity(k==3?.90:.34);d.DrawGeometry(null,k==3?bright:thin,path);d.Pop();
   if(k==3){d.PushOpacity(.17);d.DrawGeometry(null,baseLine,path);d.Pop();}
  }
  // Travelling ion pulses follow the spherical surface.
  for(int k=0;k<82;k++){
   double v=k*2.39996,lat=(k+.5)/82*2-1,lon=v+a*(1+k%3),radius=Math.Sqrt(1-lat*lat);
   double xx=Math.Cos(lon)*radius,depth=Math.Sin(lon)*radius;
   var p=new Point(cx+xx*266,cy+lat*257+depth*21);
   d.PushOpacity((.55+.45*Math.Sin(v+6*a))*(.62+.35*depth));light(d,p,4+k%6,false);d.Pop();
  }
  // Satellite around the miniature globe and the two radar scopes.
  double b=3*a,c=Math.Cos(b)*135,s=Math.Sin(b)*36;
  light(d,new Point(1503+c*.94+s*.342,178-c*.342+s*.94),16,true);
  for(int j=0;j<2;j++){
   double xx=j==0?1525:480,yy=j==0?619:156,rx=j==0?92:37,ry=j==0?41:37;
   double u=a*(j==0?4:-3);
   Point tip=new Point(xx+rx*Math.Cos(u),yy+ry*Math.Sin(u));
   d.PushOpacity(.63);d.DrawLine(thin,new Point(xx,yy),tip);d.Pop();light(d,tip,10,false);
  }
  for(int k=0;k<21;k++){
   double h=(9+Math.Sin(k*.53-4*a)*6+Math.Cos(k*.97+9*a)*3)*(1+.13*Math.Sin(a*7));
   d.PushOpacity(.74);d.DrawRectangle(cyan,null,new Rect(1437+10*k,345-h,3,h));d.Pop();
  }
  for(int k=0;k<6;k++){
   double r=(.5+.5*Math.Sin(a*5+k*2.3));d.PushOpacity(.4+.55*r);light(d,At(376,k*pi/3),7+8*r,true);d.Pop();
  }
 }
}
class Program:Application {
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern IntPtr FindWindow(string cls,string title);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern IntPtr FindWindowEx(IntPtr parent,IntPtr prev,string cls,string title);
 [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h,IntPtr after,int x,int y,int w,int height,uint flags);
 [DllImport("user32.dll")] static extern bool IsWindow(IntPtr h);
 [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h,out Box rect);
 [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr h,out Box rect);
 [DllImport("user32.dll")] static extern IntPtr SendMessageTimeout(IntPtr h,uint m,IntPtr wp,IntPtr lp,uint f,uint ms,out IntPtr result);
 [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr h,int i);
 [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] static extern bool IsZoomed(IntPtr w);
 [StructLayout(LayoutKind.Sequential)] struct Box{public int L,T,R,B;}
 Window menu;
 Holo preview=new Holo(),wall;
 HwndSource host;
 F.NotifyIcon tray;
 Button apply,stop;
 TextBlock info;
 int tick;
 Stopwatch clock=new Stopwatch();
 static Viewbox Fit(Holo art){return new Viewbox{Stretch=Stretch.UniformToFill,ClipToBounds=true,Child=art};}
 static Button Btn(string name,bool active){
  return new Button{Content=name,FontSize=14,FontWeight=FontWeights.SemiBold,Height=40,Padding=new Thickness(18,0,18,0),BorderThickness=new Thickness(0),Margin=new Thickness(8,0,0,0),Background=active?Brushes.Turquoise:Brushes.DarkSlateGray,Foreground=active?Brushes.Black:Brushes.White};
 }
 void OpenMenu(){menu.Show();menu.WindowState=WindowState.Normal;menu.Activate();}
 void Detach(){
  if(host!=null){host.Dispose();host=null;}wall=null;
  stop.IsEnabled=false;apply.IsEnabled=true;tray.Visible=false;
  info.Text="미리보기   /   적용 후 알림 영역에서 종료할 수 있어요.";
 }
 void Attach(){
  if(host!=null)return;
  try{
   var z=IntPtr.Zero;var prog=FindWindow("Progman",null);
   if(prog==z)throw new Exception();
   IntPtr result;
   SendMessageTimeout(prog,0x052c,(IntPtr)13,(IntPtr)0,2,1000,out result);
   SendMessageTimeout(prog,0x052c,(IntPtr)13,(IntPtr)1,2,1000,out result);
   var def=FindWindowEx(prog,z,"SHELLDLL_DefView",null);
   var parent=prog;IntPtr after=def;
   if(def==z|| (GetWindowLong(prog,-20)&0x200000)==0){
    var top=z;parent=z;after=z;
    while((top=FindWindowEx(z,top,null,null))!=z){
     if(FindWindowEx(top,z,"SHELLDLL_DefView",null)==z)continue;
     parent=FindWindowEx(z,top,"WorkerW",null);break;
    }
   }
   Box rc;
   if(parent==z||!GetClientRect(parent,out rc)||rc.R<10)throw new Exception();
   var par=new HwndSourceParameters("Holo Wallpaper",rc.R,rc.B);
   par.ParentWindow=parent;par.WindowStyle=0x50000000;par.ExtendedWindowStyle=0x08000080;
   host=new HwndSource(par);
   host.CompositionTarget.BackgroundColor=Colors.Black;
   wall=new Holo();
   host.RootVisual=Fit(wall);
   if(!SetWindowPos(host.Handle,after,0,0,rc.R,rc.B,0x50))throw new Exception();
   stop.IsEnabled=true;apply.IsEnabled=false;info.Text="배경화면 실행 중   /   종료하면 원래 배경으로 돌아갑니다.";
   tray.Visible=true;menu.Hide();
   tray.ShowBalloonTip(2500,"홀로그램 배경화면","알림 영역의 아이콘을 우클릭하면 종료할 수 있어요.",F.ToolTipIcon.Info);
  }catch{Detach();OpenMenu();MessageBox.Show("이 환경에서 바탕화면을 연결할 수 없어요. 미리보기는 계속 사용할 수 있어요.");}
 }
 void Frame(object o,EventArgs e){
  bool visible=menu.IsVisible&&menu.WindowState!=WindowState.Minimized;
  if(visible){preview.t=clock.Elapsed.TotalSeconds;preview.InvalidateVisual();}
  if(host==null)return;
  if(host.IsDisposed||!IsWindow(host.Handle)){Detach();OpenMenu();return;}
  IntPtr top=GetForegroundWindow();Box r;
  if(top!=FindWindow("Progman",null)&&top!=host.Handle&&GetWindowRect(top,out r)){
   var bounds=F.Screen.PrimaryScreen.Bounds;
   if(IsZoomed(top)||(r.L<=0&&r.T<=0&&r.R>=bounds.Width&&r.B>=bounds.Height&&FindWindowEx(top,IntPtr.Zero,"SHELLDLL_DefView",null)==IntPtr.Zero))return;
  }
  if(F.SystemInformation.PowerStatus.PowerLineStatus==F.PowerLineStatus.Offline&&++tick%2!=0)return;
  wall.t=clock.Elapsed.TotalSeconds;wall.InvalidateVisual();
 }
 void Init(){
  menu=new Window{Title="홀로그램  ·  라이브 배경화면",Width=1000,Height=648,MaxWidth=SystemParameters.WorkArea.Width,MaxHeight=SystemParameters.WorkArea.Height,MinWidth=680,MinHeight=440,Background=new SolidColorBrush(Color.FromRgb(5,17,31)),WindowStartupLocation=WindowStartupLocation.CenterScreen};
  var grid=new DockPanel();var bar=new DockPanel{Margin=new Thickness(18,12,18,12)};
  DockPanel.SetDock(bar,Dock.Bottom);
  apply=Btn("배경화면 적용",true);stop=Btn("적용 해제",false);
  foreach(var button in new[]{apply,stop}){DockPanel.SetDock(button,Dock.Right);bar.Children.Add(button);}
  info=new TextBlock{Foreground=Brushes.LightCyan,VerticalAlignment=VerticalAlignment.Center,FontSize=13,TextWrapping=TextWrapping.Wrap};
  bar.Children.Add(info);grid.Children.Add(bar);
  grid.Children.Add(new Viewbox{Stretch=Stretch.Uniform,Child=preview});menu.Content=grid;
  tray=new F.NotifyIcon{Icon=System.Drawing.SystemIcons.Information,Text="홀로그램 배경화면"};
  var context=new F.ContextMenuStrip();
  context.Items.Add("미리보기 열기",null,(s,e)=>OpenMenu());
  context.Items.Add("종료 · 원래 배경 복원",null,(s,e)=>menu.Close());
  tray.ContextMenuStrip=context;tray.DoubleClick+=(s,e)=>OpenMenu();
  apply.Click+=(s,e)=>Attach();stop.Click+=(s,e)=>Detach();
  menu.Closed+=(s,e)=>{Detach();tray.Dispose();Shutdown();};
  Detach();menu.Show();clock.Start();
  var timer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(33)};
  timer.Tick+=Frame;timer.Start();
 }
 static void Render(string dir){
  var v=new Holo();v.Measure(new Size(1672,941));v.Arrange(new Rect(0,0,1672,941));
  foreach(double tt in new double[]{0,2.6,16}){
   v.t=tt;v.InvalidateVisual();v.UpdateLayout();
   var bmp=new RenderTargetBitmap(836,471,48,48,PixelFormats.Pbgra32);bmp.Render(v);
   var png=new PngBitmapEncoder();png.Frames.Add(BitmapFrame.Create(bmp));
   using(var stream=File.Create(Path.Combine(dir,"preview"+(int)tt+".png")))png.Save(stream);
  }
 }
 [STAThread] static void Main(string[] args){
  SetProcessDPIAware();
  if(args.Length==2&&args[0]=="--render"){Render(args[1]);return;}
  using(var single=new System.Threading.Mutex(false,"Local\\QuestHoloDeskWindow")){
   if(!single.WaitOne(0)){MessageBox.Show("이미 실행 중이에요. 알림 영역에서 홀로그램 아이콘을 더블클릭하세요.");return;}
   var app=new Program();app.Init();app.Run();
  }
 }
}
