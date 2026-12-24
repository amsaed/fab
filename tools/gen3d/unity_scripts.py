"""C# runtime scripts shipped inside the HEXFORGE unitypackage."""

THEME_SWITCHER = r"""using UnityEngine;

namespace Hexforge
{
    /// <summary>
    /// Swaps every target renderer between HEXFORGE theme materials at runtime.
    /// Assign HexforgeClean / HexforgeRust from Materials/Hexforge/.
    /// </summary>
    [DisallowMultipleComponent]
    public class HexforgeThemeSwitcher : MonoBehaviour
    {
        [System.Serializable]
        public class Theme
        {
            public string name = "Clean Hull";
            public Material material;
        }

        [Tooltip("Theme materials, e.g. HexforgeClean and HexforgeRust.")]
        public Theme[] themes;

        [Tooltip("Renderers that receive the active theme material.")]
        public Renderer[] targets;

        int _current;

        public int Current => _current;

        public void SetTheme(int index)
        {
            if (themes == null || themes.Length == 0)
            {
                Debug.LogWarning("[Hexforge] Assign theme materials first.", this);
                return;
            }

            _current = Mathf.Clamp(index, 0, themes.Length - 1);
            Material mat = themes[_current].material;
            if (mat == null || targets == null)
                return;

            foreach (Renderer r in targets)
            {
                if (r != null)
                    r.sharedMaterial = mat;
            }
        }

        public void ToggleTheme()
        {
            int count = themes != null && themes.Length > 0 ? themes.Length : 1;
            SetTheme((_current + 1) % count);
        }
    }
}
"""

GRID_SNAP = r"""using UnityEngine;

namespace Hexforge
{
    /// <summary>
    /// Snaps this transform to the HEXFORGE 2 m building grid.
    /// Walls/floors: snap X+Z. Props on the floor: X+Z only.
    /// </summary>
    [DisallowMultipleComponent]
    public class HexforgeGridSnap : MonoBehaviour
    {
        public float cellSize = 2f;
        public bool snapX = true;
        public bool snapY = false;
        public bool snapZ = true;
        public bool snapContinuously = false;

        void LateUpdate()
        {
            if (snapContinuously)
                Snap();
        }

        public void Snap()
        {
            Vector3 p = transform.position;
            transform.position = new Vector3(
                snapX ? Mathf.Round(p.x / cellSize) * cellSize : p.x,
                snapY ? Mathf.Round(p.y / cellSize) * cellSize : p.y,
                snapZ ? Mathf.Round(p.z / cellSize) * cellSize : p.z);
        }
    }
}
"""
