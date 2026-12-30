/*  OpenFOAM's interFoam with a faster smoothing of the local time step. Licence: GPL-3.0-or-later.
    The solver itself is included from the installed OpenFOAM, unchanged. Its headers are read first, and then its one
    call to fvc::smooth is pointed at fvc::orderedSmooth. */
#include "fvCFD.H"
#include "dynamicFvMesh.H"
#include "CMULES.H"
#include "EulerDdtScheme.H"
#include "localEulerDdtScheme.H"
#include "CrankNicolsonDdtScheme.H"
#include "subCycle.H"
#include "immiscibleIncompressibleTwoPhaseMixture.H"
#include "incompressibleInterPhaseTransportModel.H"
#include "turbulentTransportModel.H"
#include "pimpleControl.H"
#include "fvOptions.H"
#include "CorrectPhi.H"
#include "fvcSmooth.H"
#include "clockTime.H"
#include "orderedSmooth.H"

#define smooth orderedSmooth
#include "interFoam.C"
