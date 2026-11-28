import Foundation
import CoreAudio
import AudioToolbox
import AVFoundation

struct Config {
    var duration: Double = 6.0
    var outputPath: String = "capture.wav"
    var processQuery: String = "ableton"
    var captureAll: Bool = false
    var listOnly: Bool = false
}

func parseArgs() -> Config {
    var cfg = Config()
    let args = CommandLine.arguments
    var i = 1
    while i < args.count {
        switch args[i] {
        case "--duration", "-d":
            if i + 1 < args.count, let v = Double(args[i + 1]) { cfg.duration = v; i += 1 }
        case "--output", "-o":
            if i + 1 < args.count { cfg.outputPath = args[i + 1]; i += 1 }
        case "--process", "-p":
            if i + 1 < args.count { cfg.processQuery = args[i + 1]; i += 1 }
        case "--all":
            cfg.captureAll = true
        case "--list":
            cfg.listOnly = true
        default:
            break
        }
        i += 1
    }
    return cfg
}

struct AudioProcessInfo {
    let objectID: AudioObjectID
    let pid: pid_t
    let bundleID: String
    let isRunningOutput: Bool
}

func getAudioProcesses() -> [AudioProcessInfo] {
    var addr = AudioObjectPropertyAddress(
        mSelector: kAudioHardwarePropertyProcessObjectList,
        mScope: kAudioObjectPropertyScopeGlobal,
        mElement: kAudioObjectPropertyElementMain
    )
    var dataSize: UInt32 = 0
    guard AudioObjectGetPropertyDataSize(AudioObjectID(kAudioObjectSystemObject), &addr, 0, nil, &dataSize) == noErr else {
        return []
    }
    let count = Int(dataSize) / MemoryLayout<AudioObjectID>.size
    var ids = [AudioObjectID](repeating: 0, count: count)
    guard AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &addr, 0, nil, &dataSize, &ids) == noErr else {
        return []
    }

    var results: [AudioProcessInfo] = []
    for objID in ids {
        var pid: pid_t = 0
        var pidSize = UInt32(MemoryLayout<pid_t>.size)
        var pidAddr = AudioObjectPropertyAddress(
            mSelector: kAudioProcessPropertyPID,
            mScope: kAudioObjectPropertyScopeGlobal,
            mElement: kAudioObjectPropertyElementMain
        )
        AudioObjectGetPropertyData(objID, &pidAddr, 0, nil, &pidSize, &pid)

        var bundleRef: Unmanaged<CFString>?
        var bundleSize = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
        var bundleAddr = AudioObjectPropertyAddress(
            mSelector: kAudioProcessPropertyBundleID,
            mScope: kAudioObjectPropertyScopeGlobal,
            mElement: kAudioObjectPropertyElementMain
        )
        var bundleID = ""
        if AudioObjectGetPropertyData(objID, &bundleAddr, 0, nil, &bundleSize, &bundleRef) == noErr,
           let cfStr = bundleRef?.takeRetainedValue() {
            bundleID = cfStr as String
        }

        var running: UInt32 = 0
        var runSize = UInt32(MemoryLayout<UInt32>.size)
        var runAddr = AudioObjectPropertyAddress(
            mSelector: kAudioProcessPropertyIsRunningOutput,
            mScope: kAudioObjectPropertyScopeGlobal,
            mElement: kAudioObjectPropertyElementMain
        )
        AudioObjectGetPropertyData(objID, &runAddr, 0, nil, &runSize, &running)

        results.append(AudioProcessInfo(
            objectID: objID,
            pid: pid,
            bundleID: bundleID,
            isRunningOutput: running != 0
        ))
    }
    return results
}

func die(_ msg: String, code: Int32 = 1) -> Never {
    fputs("ERROR: \(msg)\n", stderr)
    exit(code)
}

@available(macOS 14.2, *)
func runCapture(_ cfg: Config) {
    let procs = getAudioProcesses()
    if cfg.listOnly {
        for p in procs {
            print("obj=\(p.objectID) pid=\(p.pid) running=\(p.isRunningOutput) bundle=\(p.bundleID)")
        }
        return
    }

    let tapDesc: CATapDescription
    if cfg.captureAll {
        tapDesc = CATapDescription(stereoGlobalTapButExcludeProcesses: [])
        print("Tapping: ALL system audio")
    } else {
        let q = cfg.processQuery.lowercased()
        let matches = procs.filter { $0.bundleID.lowercased().contains(q) }
        guard let target = matches.first(where: { $0.isRunningOutput }) ?? matches.first else {
            fputs("Available audio processes:\n", stderr)
            for p in procs {
                fputs("  obj=\(p.objectID) pid=\(p.pid) running=\(p.isRunningOutput) bundle=\(p.bundleID)\n", stderr)
            }
            die("No audio process matching '\(cfg.processQuery)'. Make sure Ableton Live is open (and audio engine active) or use --all.")
        }
        tapDesc = CATapDescription(stereoMixdownOfProcesses: [target.objectID])
        print("Tapping process: \(target.bundleID) (pid=\(target.pid), obj=\(target.objectID), running=\(target.isRunningOutput))")
    }

    tapDesc.name = "ableton-ear"
    tapDesc.uuid = UUID()
    tapDesc.isPrivate = true
    tapDesc.muteBehavior = .unmuted

    var tapID: AudioObjectID = kAudioObjectUnknown
    let tapStatus = AudioHardwareCreateProcessTap(tapDesc, &tapID)
    guard tapStatus == noErr else {
        die("AudioHardwareCreateProcessTap failed (OSStatus=\(tapStatus)). Check macOS Privacy & Security -> System Audio Recording Only.")
    }
    defer {
        AudioHardwareDestroyProcessTap(tapID)
    }

    // Read tap audio format
    var tapFormat = AudioStreamBasicDescription()
    var fmtSize = UInt32(MemoryLayout<AudioStreamBasicDescription>.size)
    var fmtAddr = AudioObjectPropertyAddress(
        mSelector: kAudioTapPropertyFormat,
        mScope: kAudioObjectPropertyScopeGlobal,
        mElement: kAudioObjectPropertyElementMain
    )
    let fmtStatus = AudioObjectGetPropertyData(tapID, &fmtAddr, 0, nil, &fmtSize, &tapFormat)
    guard fmtStatus == noErr else {
        die("Failed to read tap format (OSStatus=\(fmtStatus))")
    }
    print("Tap format: \(Int(tapFormat.mSampleRate)) Hz, \(tapFormat.mChannelsPerFrame) ch, bits=\(tapFormat.mBitsPerChannel)")

    // Create private aggregate device containing the tap
    let aggUID = "com.antigravity.ableton-ear.\(UUID().uuidString)"
    let aggDesc: [String: Any] = [
        kAudioAggregateDeviceNameKey as String: "ableton-ear-agg",
        kAudioAggregateDeviceUIDKey as String: aggUID,
        kAudioAggregateDeviceIsPrivateKey as String: true,
        kAudioAggregateDeviceIsStackedKey as String: false,
        kAudioAggregateDeviceTapAutoStartKey as String: true,
        kAudioAggregateDeviceTapListKey as String: [
            [
                kAudioSubTapUIDKey as String: tapDesc.uuid.uuidString,
                kAudioSubTapDriftCompensationKey as String: true
            ]
        ]
    ]

    var aggID: AudioObjectID = kAudioObjectUnknown
    let aggStatus = AudioHardwareCreateAggregateDevice(aggDesc as CFDictionary, &aggID)
    guard aggStatus == noErr else {
        die("AudioHardwareCreateAggregateDevice failed (OSStatus=\(aggStatus))")
    }
    defer {
        AudioHardwareDestroyAggregateDevice(aggID)
    }

    // Prepare output WAV file (16-bit PCM for compact, universal audio reading)
    guard let inputAVFormat = AVAudioFormat(streamDescription: &tapFormat) else {
        die("Failed to build AVAudioFormat from tap ASBD")
    }
    let outURL = URL(fileURLWithPath: cfg.outputPath)
    try? FileManager.default.removeItem(at: outURL)

    let outSettings: [String: Any] = [
        AVFormatIDKey: kAudioFormatLinearPCM,
        AVSampleRateKey: tapFormat.mSampleRate,
        AVNumberOfChannelsKey: Int(tapFormat.mChannelsPerFrame),
        AVLinearPCMBitDepthKey: 16,
        AVLinearPCMIsFloatKey: false,
        AVLinearPCMIsBigEndianKey: false,
        AVLinearPCMIsNonInterleaved: false
    ]

    let audioFile: AVAudioFile
    do {
        audioFile = try AVAudioFile(
            forWriting: outURL,
            settings: outSettings,
            commonFormat: inputAVFormat.commonFormat,
            interleaved: inputAVFormat.isInterleaved
        )
    } catch {
        die("Failed to open output WAV '\(cfg.outputPath)': \(error)")
    }

    let writeQueue = DispatchQueue(label: "ableton-ear.write")
    var peakAbs: Float = 0.0
    var sumSquares: Double = 0.0
    var totalFrames: Int64 = 0
    var stopRecording = false

    var ioProcID: AudioDeviceIOProcID?
    let procStatus = AudioDeviceCreateIOProcIDWithBlock(&ioProcID, aggID, nil) { _, inInputData, _, _, _ in
        if stopRecording { return }
        let abl = UnsafeMutableAudioBufferListPointer(UnsafeMutablePointer(mutating: inInputData))
        guard let firstBuf = abl.first, firstBuf.mDataByteSize > 0 else { return }

        let bytesPerFrame = Int(tapFormat.mBytesPerFrame)
        guard bytesPerFrame > 0 else { return }
        let frameCount = AVAudioFrameCount(Int(firstBuf.mDataByteSize) / bytesPerFrame)
        guard frameCount > 0 else { return }

        guard let pcmBuf = AVAudioPCMBuffer(pcmFormat: inputAVFormat, frameCapacity: frameCount) else { return }
        pcmBuf.frameLength = frameCount

        let dstABL = UnsafeMutableAudioBufferListPointer(pcmBuf.mutableAudioBufferList)
        let bufCount = min(abl.count, dstABL.count)
        var localPeak: Float = 0.0
        var localSq: Double = 0.0
        var localSamples: Int = 0

        for b in 0..<bufCount {
            if let src = abl[b].mData, let dst = dstABL[b].mData {
                let copyBytes = min(Int(abl[b].mDataByteSize), Int(dstABL[b].mDataByteSize))
                memcpy(dst, src, copyBytes)
                let floatCount = copyBytes / MemoryLayout<Float>.size
                let fptr = src.assumingMemoryBound(to: Float.self)
                for s in 0..<floatCount {
                    let v = fptr[s]
                    let av = abs(v)
                    if av > localPeak { localPeak = av }
                    localSq += Double(v) * Double(v)
                }
                localSamples += floatCount
            }
        }

        writeQueue.async {
            do {
                try audioFile.write(from: pcmBuf)
                if localPeak > peakAbs { peakAbs = localPeak }
                sumSquares += localSq
                totalFrames += Int64(frameCount)
            } catch {
                fputs("Write error: \(error)\n", stderr)
            }
        }
    }

    guard procStatus == noErr, let validProcID = ioProcID else {
        die("AudioDeviceCreateIOProcIDWithBlock failed (OSStatus=\(procStatus))")
    }
    defer {
        AudioDeviceStop(aggID, validProcID)
        AudioDeviceDestroyIOProcID(aggID, validProcID)
    }

    let startStatus = AudioDeviceStart(aggID, validProcID)
    guard startStatus == noErr else {
        die("AudioDeviceStart failed (OSStatus=\(startStatus))")
    }

    print("Recording \(cfg.duration)s -> \(cfg.outputPath) ...")
    Thread.sleep(forTimeInterval: cfg.duration)

    stopRecording = true
    AudioDeviceStop(aggID, validProcID)
    writeQueue.sync {}

    let peakDb = peakAbs > 1e-9 ? 20.0 * log10(Double(peakAbs)) : -Double.infinity
    let channels = max(1, Int(tapFormat.mChannelsPerFrame))
    let rms = totalFrames > 0 ? sqrt(sumSquares / Double(totalFrames * Int64(channels))) : 0.0
    let rmsDb = rms > 1e-9 ? 20.0 * log10(rms) : -Double.infinity
    let capturedSec = Double(totalFrames) / tapFormat.mSampleRate

    print(String(format: "Done: %.2fs (%lld frames), peak=%.1f dBFS, rms=%.1f dBFS", capturedSec, totalFrames, peakDb, rmsDb))
    if peakAbs < 1e-6 {
        fputs("WARNING: Captured audio is silent. Check macOS System Audio Recording permission or ensure Live is playing.\n", stderr)
    }
}

let cfg = parseArgs()
if #available(macOS 14.2, *) {
    runCapture(cfg)
} else {
    die("macOS 14.2+ is required for CoreAudio Process Tap.")
}
