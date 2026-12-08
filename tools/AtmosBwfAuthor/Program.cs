using System;
using System.IO;
using Cavern;
using Cavern.Format;
using Cavern.Format.Environment;
using Cavern.Format.Renderers;
using Cavern.Format.Utilities;

namespace AtmosBwfAuthor;

class Program {
    static void Main(string[] args) {
        string inPath = args.Length > 0 ? args[0] : "/home/ubuntu/hatim/phase9/surround/06_surround_5.1_master_48k.wav";
        string outPath = args.Length > 1 ? args[1] : "/home/ubuntu/hatim/phase9/surround/06_dolby_atmos_master.adm.wav";

        Console.WriteLine($"[AtmosBwfAuthor] Reading 48kHz 5.1 master from: {inPath}");
        using RIFFWaveReader reader = new(inPath);
        reader.ReadHeader();
        Console.WriteLine($"[AtmosBwfAuthor] Input Channels: {reader.ChannelCount}, SampleRate: {reader.SampleRate}, Length: {reader.Length} samples ({reader.Length/(double)reader.SampleRate:F1}s)");

        Listener listener = new(false) {
            SampleRate = reader.SampleRate,
            UpdateRate = 512
        };

        Renderer renderer = reader.GetRenderer();
        Console.WriteLine($"[AtmosBwfAuthor] Initializing DolbyAtmosBWFWriter: {outPath}");
        using (DolbyAtmosBWFWriter writer = new(outPath, listener, reader.Length, BitDepth.Int24, renderer)) {
            Console.WriteLine("[AtmosBwfAuthor] Transcoding audio & authoring ITU-R BS.2076 ADM BWF XML metadata...");
            Transcoder.Transcode(reader, writer);
        }

        Console.WriteLine($"[AtmosBwfAuthor] Completed! Dolby Atmos ADM BWF master saved to {outPath}");
    }
}
