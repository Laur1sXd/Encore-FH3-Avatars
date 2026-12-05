using System.IO.Compression;
using System.Text.Json;
using ForzaTools.Bundles;
using ForzaTools.Bundles.Blobs;
using ForzaTools.Bundles.Metadata;
using ForzaTechStudio.Services;

if(args.Length!=2)throw new ArgumentException("ModelProbe <driver.zip> <out.json>");
if(args[0].EndsWith(".materialbin",StringComparison.OrdinalIgnoreCase) || args[0].EndsWith(".shaderbin",StringComparison.OrdinalIgnoreCase)) {
 var material=new Bundle();using var input=File.OpenRead(args[0]);material.Load(input);
 var opt=new JsonSerializerOptions{WriteIndented=true,IncludeFields=true};
 File.WriteAllText(args[1],JsonSerializer.Serialize(material.Blobs.Select(b=>new{type=b.GetType().Name,name=b.GetMetadataByTag<NameMetadata>(BundleMetadata.TAG_METADATA_Name)?.Name,parameters=(b as MaterialShaderParameterBlob)?.Parameters,data=JsonSerializer.SerializeToElement(b,b.GetType(),opt)}),opt));
 Console.WriteLine($"Read material {material.Blobs.Count} blobs");return;
}
if(args[0].EndsWith(".swatchbin",StringComparison.OrdinalIgnoreCase)) {
 var texbundle=new Bundle(); using var file=File.OpenRead(args[0]);texbundle.Load(file);
 var tex=texbundle.Blobs.OfType<TextureContentBlob>().First();
 var meta=tex.GetMetadataByTag<TextureContentHeaderMetadata>(BundleMetadata.TAG_METADATA_TextureContentHeader)!;
 meta.ParseWithBlobVersion(tex.VersionMajor,tex.VersionMinor);
 File.WriteAllBytes(args[1],meta.DurangoHeader is {} dh ? Detile.FirstMip(dh,tex.Data):tex.Data);
 var opt=new JsonSerializerOptions{WriteIndented=true,IncludeFields=true};
 File.WriteAllText(args[1]+".json",JsonSerializer.Serialize(new{meta.PCHeader,meta.DurangoHeader},opt));
 Console.WriteLine($"Texture {tex.Data.Length} bytes");
 return;
}
if(args[0].EndsWith(".lzx",StringComparison.OrdinalIgnoreCase)) {
 using var src=File.OpenRead(args[0]); using var dst=File.Create(args[1]);
 using var br=new BinaryReader(src);
 while(src.Position<src.Length) { var size=br.ReadInt32();var offset=br.ReadInt32();var count=br.ReadInt32();
  var input=new MemoryStream(br.ReadBytes(size));var output=new MemoryStream();
  var decoder=new Microsoft.Xna.Framework.Content.LzxDecoder(15);
  var status=decoder.Decompress(input,size,output,count);
  if(status!=0 || output.Length!=count || dst.Position!=offset)throw new InvalidDataException($"LZX {status}");
  output.Position=0;output.CopyTo(dst);
 }
 Console.WriteLine($"Decoded {dst.Length} bytes");return;
}
using var zip=ZipFile.OpenRead(args[0]);
using var source=zip.GetEntry("driver.modelbin")!.Open();
using var ms=new MemoryStream(); source.CopyTo(ms);ms.Position=0;
var bundle=new Bundle(); bundle.Load(ms);
var options=new JsonSerializerOptions{WriteIndented=true,IncludeFields=true};
var records=bundle.Blobs.Select((b,i)=>new{
 index=i,tag=$"{b.Tag:X8}",type=b.GetType().Name,
 name=b.Metadatas.OfType<NameMetadata>().FirstOrDefault()?.Name,
 identifier=b.Metadatas.OfType<IdentifierMetadata>().FirstOrDefault()?.Id,
 parameters=(b as MaterialBlob)?.Bundle?.Blobs.OfType<MaterialShaderParameterBlob>().SelectMany(x=>x.Parameters).ToArray(),
 raw=b switch { VertexBufferBlob v=>v.Header.GetRawData(),IndexBufferBlob v=>v.Header.GetRawData(),SkinBufferBlob v=>v.Header.GetRawData(), _=>Array.Empty<byte>()},
 data=JsonSerializer.SerializeToElement(b,b.GetType(),options)
}).ToArray();
var extracted=new ModelImporter().ExtractModels(bundle);
var meshes=extracted.Meshes.Where(m=>m.SourceMesh.MaterialId>=0 && m.SourceMesh.LODFlags==2).Select(m=>new{
 m.Name,m.MaterialName,m.Normals,m.UVs,m.UvChannels,m.Indices,m.RawPositions,m.MinVertexIndex,m.BoneTransform,
 m.SourceMesh
}).ToArray();
File.WriteAllText(args[1],JsonSerializer.Serialize(new{blobs=records,meshes,logs=extracted.Logs},options));
Console.WriteLine(JsonSerializer.Serialize(new{blobs=records.Length,meshes=meshes.Length,types=records.GroupBy(x=>x.type).ToDictionary(g=>g.Key,g=>g.Count()),output=args[1]}));
