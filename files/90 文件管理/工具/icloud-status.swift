import Foundation
let base = URL(fileURLWithPath: NSHomeDirectory()).appendingPathComponent("Library/Mobile Documents/com~apple~CloudDocs/本机资料备份")
let keys: [URLResourceKey] = [.isRegularFileKey, .isUbiquitousItemKey, .ubiquitousItemIsUploadedKey, .ubiquitousItemIsUploadingKey, .ubiquitousItemUploadingErrorKey, .fileSizeKey]
var uploaded=0, pending=0, unknown=0, total=0
var bytes: Int64=0, uploadedBytes: Int64=0
var examples=[[String:Any]]()
if let items=FileManager.default.enumerator(at:base, includingPropertiesForKeys:keys, options:[]) {
 for case let url as URL in items {
  do {
   let v=try url.resourceValues(forKeys:Set(keys))
   guard v.isRegularFile == true else { continue }
   total += 1; let size=Int64(v.fileSize ?? 0); bytes += size
   if v.isUbiquitousItem == true && v.ubiquitousItemIsUploaded == true {uploaded += 1;uploadedBytes += size}
   else {
    if v.isUbiquitousItem == true {pending += 1} else {unknown += 1}
    if examples.count < 8 {examples.append(["path":url.path.replacingOccurrences(of:base.path+"/",with:""),"uploading":v.ubiquitousItemIsUploading ?? false,"error":v.ubiquitousItemUploadingError?.localizedDescription ?? ""])}
   }
  } catch {unknown += 1}
 }
}
let copyComplete=FileManager.default.fileExists(atPath:base.appendingPathComponent("复制清单.json").path)
let out:[String:Any] = ["time":ISO8601DateFormatter().string(from:Date()),"copy_manifest_exists":copyComplete,"total_files":total,"uploaded_files":uploaded,"pending_files":pending,"unknown_files":unknown,"total_bytes":bytes,"uploaded_bytes":uploadedBytes,"all_uploaded":copyComplete && total>0 && pending==0 && unknown==0,"pending_examples":examples]
let data=try JSONSerialization.data(withJSONObject:out,options:[.prettyPrinted,.sortedKeys])
FileHandle.standardOutput.write(data)
FileHandle.standardOutput.write(Data("\n".utf8))
