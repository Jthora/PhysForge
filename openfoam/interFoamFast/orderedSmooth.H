/*  Smooths the local time step with far fewer visits to each cell than OpenFOAM's fvc::smooth.
    Copyright (C) 2026 PhysForge contributors. Licence: GPL-3.0-or-later, like OpenFOAM, which this file is built with.

    The task. No cell may hold less than its neighbour's value divided by r = 1 + coeff. The smallest field that obeys this is
        new(i) = max over all cells j of  old(j) / r^(number of cells from j to i)
    so there is one right answer, whatever the order of work.

    OpenFOAM spreads every steep value outwards at the same time, so a cell can be raised again and again as larger values
    arrive. Here the largest values go first. Cells are sorted into bands, each a factor r wide. A cell in band k can only
    raise its neighbours into band k + 1, so each cell passes its value on about once. Cells in one band do not depend on
    each other, which leaves the door open to doing a whole band at once on a graphics card.

    Differences: OpenFOAM ignores changes under 1%, and this version does not.
*/
#ifndef orderedSmooth_H
#define orderedSmooth_H

#include "volFields.H"
#include "syncTools.H"
#include "fvcSmooth.H"
#include <vector>
#include <cmath>

namespace Foam
{
namespace fvc
{

inline void orderedSmoothOnly(volScalarField& field, const scalar coeff)
{
    const fvMesh& mesh = field.mesh();
    const scalar down = 1/(1 + coeff), band = std::log(1 + coeff), top = gMax(field.primitiveField());
    scalarField& v = field.primitiveFieldRef();
    const labelListList& next = mesh.cellCells();
    const labelUList& own = mesh.owner();
    const labelUList& nei = mesh.neighbour();

    std::vector<std::vector<label>> bands;
    labelList where(v.size(), -1);                      // the band each cell waits in, or -1

    const auto wait = [&](const label c, const label k)
    {
        if (where[c] == k) return;
        if (size_t(k) >= bands.size()) bands.resize(k + 1);
        where[c] = k; bands[k].push_back(c);
    };
    const auto bandOf = [&](const scalar x) { return max(label(0), label(std::log(top/max(x, VSMALL))/band)); };

    forAll(own, f)                                      // cells that are too large for a neighbour
    {
        const label a = own[f], b = nei[f];
        if (v[a]*down > v[b]) { if (where[a] < 0) wait(a, bandOf(v[a])); }
        else if (v[b]*down > v[a]) { if (where[b] < 0) wait(b, bandOf(v[b])); }
    }

    scalarField across;
    while (true)
    {
        for (size_t k = 0; k < bands.size(); ++k)
        {
            for (size_t i = 0; i < bands[k].size(); ++i)
            {
                const label c = bands[k][i];
                if (where[c] != label(k)) continue;     // raised since, and already dealt with
                where[c] = -1;
                const scalar give = v[c]*down;
                for (const label n : next[c]) if (give > v[n]) { v[n] = give; wait(n, k + 1); }
            }
            bands[k].clear();
        }

        // Values that arrive from the parts of the mesh held by other processors
        syncTools::swapBoundaryCellList(mesh, v, across);
        bool more = false;
        for (const polyPatch& p : mesh.boundaryMesh())
        {
            if (!p.coupled()) continue;
            const labelUList& cells = p.faceCells();
            forAll(cells, i)
            {
                const scalar give = across[p.start() - mesh.nInternalFaces() + i]*down;
                if (give > v[cells[i]]*(1 + 1e-12)) { v[cells[i]] = give; wait(cells[i], bandOf(give)); more = true; }
            }
        }
        if (!returnReduceOr(more)) break;
    }
    field.correctBoundaryConditions();
}


//- Chooses with PIMPLE { smoothMethod ordered; }  ordered (default), wave (OpenFOAM's own) or compare (both, and prints the difference)
inline void orderedSmooth(volScalarField& field, const scalar coeff)
{
    const word how(field.mesh().solutionDict().subDict("PIMPLE").getOrDefault<word>("smoothMethod", "ordered"));
    if (how == "wave") { smooth(field, coeff); return; }
    if (how == "compare")
    {
        volScalarField other("other", field);
        clockTime t; smooth(other, coeff); const scalar a = t.timeIncrement(); orderedSmoothOnly(field, coeff); const scalar b = t.timeIncrement();
        const scalarField change(field.primitiveField()/other.primitiveField() - 1);
        Info<< "Smoothing: wave " << a << " s, ordered " << b << " s, difference " << 100*gMin(change) << "% to " << 100*gMax(change) << "%" << endl;
        return;
    }
    orderedSmoothOnly(field, coeff);
}

} // End namespace fvc
} // End namespace Foam
#endif
