using System.Runtime.InteropServices;
using DurangoTypes;
using ForzaTools.Bundles.Metadata.TextureContentHeaders;
using ForzaTechStudio;

static class Detile {
 public static unsafe byte[] FirstMip(DurangoTextureContentHeader h,byte[] source) {
  uint dxgi=(int)h.Encoding switch {0=>71,1=>74,2=>77,3=>80,4=>81,5=>83,6=>84,7=>95,8=>96,9=>98,13=>28,19=>61,20=>65,21=>49,22=>98,_=>throw new NotSupportedException("Encoding")};
  XG_TEXTURE2D_DESC desc=default;desc.Width=h.Width;desc.Height=h.Height;desc.Format=(XG_FORMAT)dxgi;desc.SampleDesc.Count=1;desc.ArraySize=h.Depth;desc.MipLevels=h.NumMips;desc.BindFlags=(uint)XG_BIND_FLAG.XG_BIND_SHADER_RESOURCE;desc.TileMode=h.TileMode;
  XGTextureAddressComputer* comp;var status=XGImports.XGCreateTexture2DComputer(&desc,&comp);if(status!=0)throw new Exception($"XG create {status}");
  var mem=Marshal.AllocHGlobal(128*1024);
  try {
   new Span<byte>((void*)mem,128*1024).Clear();status=comp->vt->GetResourceLayout(comp,(XG_RESOURCE_LAYOUT*)mem);if(status!=0)throw new Exception($"XG layout {status}");
   byte* mip=(byte*)mem+64;ulong size=*(ulong*)mip;uint pitch=*(uint*)(mip+28);var linear=new byte[checked((int)size)];
   fixed(byte* dst=linear)fixed(byte* src=source){status=comp->vt->CopyFromSubresource(comp,dst,0,0,src,pitch,0);if(status!=0)throw new Exception($"XG copy {status}");}
   bool bc=dxgi>=71&&dxgi<=99;uint rows=bc?Math.Max(1u,((uint)h.Height+3)/4):(uint)h.Height;uint row=bc?Math.Max(1u,((uint)h.Width+3)/4)*(dxgi is 71 or 80 or 81?8u:16u):(uint)h.Width*4;
   var tight=new byte[row*rows];for(int y=0;y<rows;y++)Array.Copy(linear,(long)y*pitch,tight,(long)y*row,row);return tight;
  }finally{Marshal.FreeHGlobal(mem);}
 }
}
