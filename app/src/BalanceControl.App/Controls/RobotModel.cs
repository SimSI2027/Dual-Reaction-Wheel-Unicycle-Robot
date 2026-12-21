using System.Buffers.Binary;
using System.IO;
using System.Text.Json;
using System.Windows.Media;
using System.Windows.Media.Media3D;

namespace BalanceControl.App.Controls;

/// <summary>
/// The robot as a solid model: our own, built by <c>model/build_robot.py</c> from <c>model/dimensions.json</c> and exported as glTF. This reads the
/// one file it was made for (binary glTF: positions, normals, one plain material for each part), not glTF in general.
/// Millimetres, body frame: x forward, y to the robot's left, z up; the origin is the point where the drive wheel touches the floor.
/// </summary>
internal sealed class RobotModel
{
    /// <summary>What turns on its own, by the names the script gives: about its own z.</summary>
    internal static readonly string[] Turning = ["Reaction wheel A", "Reaction wheel B", "Drive wheel", "Drive pulley"];

    /// <summary>What shows that a clear wheel turns: bolts, screws and tape. Drawn apart, so that it can be smeared when the wheel is fast.</summary>
    internal const string Marks = " marks";

    private const double Metres = 1000;

    private static RobotModel? _shared;

    private RobotModel(IReadOnlyList<Part> parts, IReadOnlyDictionary<string, Matrix3D> rest) => (Parts, Rest) = (parts, rest);

    /// <summary>One material of one part, in one mesh. <see cref="Owner"/>: what it turns with, empty for the body.</summary>
    internal sealed record Part(string Owner, bool IsMark, string Material, Color Colour, bool IsMetal, MeshGeometry3D Mesh);

    public IReadOnlyList<Part> Parts { get; }

    /// <summary>Where each turning part sits in the body while it does not turn.</summary>
    public IReadOnlyDictionary<string, Matrix3D> Rest { get; }

    /// <summary>The model that is built into the app; read once.</summary>
    public static RobotModel Shared
    {
        get
        {
            if (_shared is null)
            {
                using var stream = typeof(RobotModel).Assembly.GetManifestResourceStream("Robot/robot.glb") ?? throw new InvalidOperationException("The robot's model is missing.");
                _shared = Read(stream);
            }

            return _shared;
        }
    }

    public static RobotModel Read(Stream stream)
    {
        using var memory = new MemoryStream();
        stream.CopyTo(memory);
        var file = memory.ToArray();
        if (file.Length < 20 || BinaryPrimitives.ReadUInt32LittleEndian(file) != 0x46546C67)
        {
            throw new InvalidDataException("This is no binary glTF file.");
        }

        var length = BinaryPrimitives.ReadInt32LittleEndian(file.AsSpan(12));
        using var json = JsonDocument.Parse(file.AsMemory(20, length));
        var reader = new Reader(json.RootElement, file.AsMemory(20 + length + 8));
        return reader.Build();
    }

    /// <summary>glTF has y up and metres; the body has z up and millimetres. A turn and a scale, for points written as rows.</summary>
    private static readonly Matrix3D ToBody = new(Metres, 0, 0, 0, 0, 0, Metres, 0, 0, -Metres, 0, 0, 0, 0, 0, 1);

    private sealed class Reader(JsonElement root, ReadOnlyMemory<byte> data)
    {
        private readonly Dictionary<(string Owner, bool Mark, int Material), MeshGeometry3D> _meshes = [];
        private readonly Dictionary<string, Matrix3D> _rest = [];

        public RobotModel Build()
        {
            var scene = root.GetProperty("scenes")[root.TryGetProperty("scene", out var s) ? s.GetInt32() : 0];
            foreach (var node in scene.GetProperty("nodes").EnumerateArray())
            {
                Walk(node.GetInt32(), Matrix3D.Identity, string.Empty, false);
            }

            var parts = _meshes.Select(m =>
            {
                m.Value.Freeze();
                var material = root.GetProperty("materials")[m.Key.Material];
                var surface = material.GetProperty("pbrMetallicRoughness");
                double[] colour = surface.TryGetProperty("baseColorFactor", out var c) ? [.. c.EnumerateArray().Select(v => v.GetDouble())] : [1, 1, 1, 1];
                var metal = !surface.TryGetProperty("metallicFactor", out var f) || f.GetDouble() > 0.5;
                return new Part(m.Key.Owner, m.Key.Mark, material.GetProperty("name").GetString() ?? string.Empty, Shown(colour), metal, m.Value);
            });
            return new RobotModel([.. parts], _rest);
        }

        /// <param name="place">From this node's parent to what it turns with (or to the body), in glTF's own axes.</param>
        private void Walk(int index, Matrix3D place, string owner, bool mark)
        {
            var node = root.GetProperty("nodes")[index];
            var name = node.TryGetProperty("name", out var n) ? n.GetString() ?? string.Empty : string.Empty;
            place = Own(node) * place;
            if (Array.IndexOf(Turning, name) >= 0)
            {
                // The part's own z in the file is Blender's z: the exporter turned every node's axes the same way, so the way into the body undoes it.
                var there = place;
                there.Append(ToBody);
                var into = ToBody;
                into.Invert();
                _rest[name] = into * there;
                (owner, place) = (name, Matrix3D.Identity);
            }

            mark |= name.EndsWith(Marks, StringComparison.Ordinal);
            if (node.TryGetProperty("mesh", out var mesh))
            {
                foreach (var piece in root.GetProperty("meshes")[mesh.GetInt32()].GetProperty("primitives").EnumerateArray())
                {
                    Add(piece, place, (owner, mark, piece.GetProperty("material").GetInt32()));
                }
            }

            if (node.TryGetProperty("children", out var children))
            {
                foreach (var child in children.EnumerateArray())
                {
                    Walk(child.GetInt32(), place, owner, mark);
                }
            }
        }

        private void Add(JsonElement piece, Matrix3D place, (string, bool, int) key)
        {
            if (!_meshes.TryGetValue(key, out var mesh))
            {
                _meshes[key] = mesh = new MeshGeometry3D();
            }

            place.Append(ToBody);
            var first = mesh.Positions.Count;
            var attributes = piece.GetProperty("attributes");
            foreach (var p in Vectors(attributes.GetProperty("POSITION").GetInt32()))
            {
                mesh.Positions.Add(place.Transform((Point3D)p));
            }

            foreach (var v in Vectors(attributes.GetProperty("NORMAL").GetInt32()))
            {
                var normal = place.Transform(v);
                normal.Normalize();
                mesh.Normals.Add(normal);
            }

            foreach (var i in Indices(piece.GetProperty("indices").GetInt32()))
            {
                mesh.TriangleIndices.Add(first + i);
            }
        }

        private static Matrix3D Own(JsonElement node)
        {
            var m = Matrix3D.Identity;
            double[]? List(string name) => node.TryGetProperty(name, out var v) ? [.. v.EnumerateArray().Select(x => x.GetDouble())] : null;
            if (List("matrix") is { } all)
            {
                return new Matrix3D(all[0], all[1], all[2], all[3], all[4], all[5], all[6], all[7], all[8], all[9], all[10], all[11], all[12], all[13], all[14], all[15]);
            }

            if (List("scale") is { } s)
            {
                m.Scale(new Vector3D(s[0], s[1], s[2]));
            }

            if (List("rotation") is { } q)
            {
                m.Rotate(new Quaternion(q[0], q[1], q[2], q[3]));
            }

            if (List("translation") is { } t)
            {
                m.Translate(new Vector3D(t[0], t[1], t[2]));
            }

            return m;
        }

        private (ReadOnlyMemory<byte> Data, int Count, int Type, int Stride) Accessor(int index, int size)
        {
            var accessor = root.GetProperty("accessors")[index];
            var view = root.GetProperty("bufferViews")[accessor.GetProperty("bufferView").GetInt32()];
            int Offset(JsonElement e) => e.TryGetProperty("byteOffset", out var o) ? o.GetInt32() : 0;
            return (data[(Offset(view) + Offset(accessor))..], accessor.GetProperty("count").GetInt32(), accessor.GetProperty("componentType").GetInt32(),
                view.TryGetProperty("byteStride", out var stride) ? stride.GetInt32() : size);
        }

        private IEnumerable<Vector3D> Vectors(int accessor)
        {
            var (bytes, count, _, stride) = Accessor(accessor, 12);
            for (var i = 0; i < count; i++)
            {
                double Of(int k) => BinaryPrimitives.ReadSingleLittleEndian(bytes.Span[((i * stride) + (k * 4))..]);
                yield return new Vector3D(Of(0), Of(1), Of(2));
            }
        }

        private IEnumerable<int> Indices(int accessor)
        {
            const int Short = 5123;
            var (bytes, count, type, _) = Accessor(accessor, 0);
            for (var i = 0; i < count; i++)
            {
                yield return type == Short ? BinaryPrimitives.ReadUInt16LittleEndian(bytes.Span[(i * 2)..]) : BinaryPrimitives.ReadInt32LittleEndian(bytes.Span[(i * 4)..]);
            }
        }

        /// <summary>The file holds light, the screen wants its own scale.</summary>
        private static Color Shown(double[] c) => Color.FromScRgb((float)c[3], (float)c[0], (float)c[1], (float)c[2]);
    }
}
