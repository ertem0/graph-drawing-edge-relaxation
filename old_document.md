EurographicsConferenceonVisualization(EuroVis)2022 Volume41(2022),Number3
R.Borgo,G.E.Marai,andT.Schreck
(GuestEditors)
Graph Drawing using Edge Relaxation
R. Higueras ,P.Escofet andJ.Cortadella
UniversitatPolitècnicadeCatalunya,Barcelona,Spain
Abstract
Graph drawing algorithms provide geometric representations that help to visualize structural information in graphs. Many
algorithms for graph drawing, e.g. spectral and force-directed methods, consider edges as attractive forces, with the edge
weightsrepresentingthestrengthoftherelationshipbetweennodes.Thispaperpresentsanoveltechniquefordrawinggraphs
that obtains better visualizations by relaxing some edges that distort the aesthetics of the graph. These edges, that act as
bridgesbetween differentregions ofthe graph,can beheuristically identifiedbyusing theedge betweennesscentrality. The
edge relaxation technique can be incorporated in any of the existing graph drawing algorithms that are sensitive to edge
weights.Theresultsobtainedforalargevarietyofgraphsshowtheeffectivenessofthetechniqueinimprovingthequalityof
thedrawings,e.g.,reducingedgecrossingsandaverageedgelength,whilepreservingthepathcontinuityoftheshortestpaths.
CCSConcepts
•Human-centeredcomputing → Graphdrawings;
1. Introduction Formathematicalreasons(propertiesofeigenvectors)andphysical
reasons(springforces),bothclassesofalgorithmsusethesquare
Graphs are formal models to represent relations between objects.
of the distance as one of the main metrics for optimization. This
Drawingsprovideintuitiveinteractionsbetweenhumansandmod-
"squaring"penaltyimpliesatendencytoreducethevarianceofthe
els.Unfortunately,themultidimensionalinformationassociatedto
edgelengths,i.e.,longedgesarehighlypenalized.Aswewillshow
a graph cannot be easily visualized in two dimensions. Thus, the
withsomeexamples,thismayhaveanegativeimpactontheaes-
problemofgraphdrawingconsistsinproviding2Dprojectionsas
theticsofthedrawing.
informativeaspossible[BETT99].
To illustrate this phenomenon, we prepared a synthetic experi-
Themainchallengeofgraphdrawingistotransfervisualinfor-
ment(seeFig.1).Wecreateda15×15gridgraphandaddedfew
mationthatmaximizestheknowledgeourbraincanacquirefroma
randomedges.Wetheninvokedthegraphdrawingstrategyusedin
pictorialrepresentation.Butthemechanismsusedbyourbrainfor
thispaper,whichconsistsof:
informationprocessingarenotwellunderstoodyet.Hereiswhere
theconceptofgraphaestheticsarisesasameanstoprovidequan-
1. Calculatingaspectralgraphdrawing[Kor05].
tifiablemetricsthathaveacorrelationwiththesubjectiveconcept
2. Usingthepositionsofthepreviousstepastheinitialconfigura-
ofbeautyinagraphvisualization[BRSG07].
tionforaforce-directedalgorithm[FR91].
Differentgraphaestheticshavebeenproposedintheliterature,
Wedidtheexperimentwithtwosetups:
includingsomeworktoevaluatetheircognitivecost [WPCM02]:
edgecrossings,edgelengths,crossingangles,pathcontinuity,etc. • Usingthefullgraphwithgridandrandomedges(Fig.1a).
Thesemetricsareapproximationstotheconceptofbeautybased • Using only the grid graph for drawing and adding the random
onexperimentaltests.However,mostgraphdrawingalgorithmsare edgesaposteriori,aftercalculatingthepositionsofthevertices
iterativeandmyopic,inthesensethattheyonlylookattheneigh- (Fig.1b).
borhoodofeachvertextoimprovetheaesthetics(e.g.,edgelength)
at each iteration, without being able to predict the impact of the Bylookingatthepicturesandthemetrics(edgecrossings),no
decisionsintheforthcomingiterations. further comments are necessary about the aesthetics of the two
drawings.
Another relevant observation is that graph drawing algorithms
usecostfunctionsthatarenotalwayswellalignedwithgraphaes- Butthiswasanexperimentwithhumanintervention,sincethe
thetics.Wehaveaclearexamplewiththealgorithmsbasedonthe random edges were known a priori and this information was ex-
spectralgraphtheoryandforce-directedalgorithms[Kor05,FR91]. plicitly used to generate a nice drawing. The crucial question is:
©2022TheAuthor(s)
ComputerGraphicsForum©2022TheEurographicsAssociationandJohn
Wiley&SonsLtd.PublishedbyJohnWiley&SonsLtd.

R.Higueras,P.Escofet&J.Cortadella/GraphDrawingusingEdgeRelaxation
|                          |     |     |     |                               |     |     | Totaledgecrossings: |     |       | 54 Totaledgecrossings: |     |     | 24    |
| ------------------------ | --- | --- | --- | ----------------------------- | --- | --- | ------------------- | --- | ----- | ---------------------- | --- | --- | ----- |
| (a)Graphdrawingalgorithm |     |     |     | (b)Human-assistedgraphdrawing |     |     |                     |     |       |                        |     |     |       |
|                          |     |     |     |                               |     |     | FDRDrivecrossings:  |     |       | 3 FDRDrivecrossings:   |     |     | 18    |
| (382edgecrossings).      |     |     |     | algorithm(179edgecrossings).  |     |     |                     |     |       |                        |     |     |       |
|                          |     |     |     |                               |     |     | Meanedgelength:     |     | 0.098 | Meanedgelength:        |     |     | 0.094 |
|                          |     |     |     |                               |     |     | Meanpathcontinuity: |     | 48.1º | Meanpathcontinuity:    |     |     | 47.5º |
Figure1:Twodrawingsofthesamegraph
(a15×15gridgraphwithfewrandomedges).
|     |     |     |     |     |     |     | (a)Beforeedgerelaxation |     |     |     | (b)Afteredgerelaxation |     |     |
| --- | --- | --- | --- | --- | --- | --- | ----------------------- | --- | --- | --- | ---------------------- | --- | --- |
Figure2:Twodrawingsofurban_streets/new-york[Pei].
woulditbepossibletodiscoverthedistortingedgesautomatically
withoutanypriorknowledgeaboutthestructureofthegraph?
Thispaperisaboutthediscoveryofdistortingedges.Wereal-
izedthatweneededmetricsprovidingglobalinformationaboutthe
structureofthegraph,andweimmediatelyresortedtographcen-
tralities[Góm19].Afterseveralexperiments,wesoonrealizedthat
theedgebetweennesscentrality[LZ13]wasprovidingveryvalu-
ableinformationtoidentifydistortingedges.
| The paper | is organized |     | as follows. | Section | 2 presents | an  |     |     |     |     |     |     |     |
| --------- | ------------ | --- | ----------- | ------- | ---------- | --- | --- | --- | --- | --- | --- | --- | --- |
overviewofthedrawingstrategyproposedinthiswork.Section3
| provides the | necessary | background |     | on graph | drawing algorithms |     |     |     |     |     |     |     |     |
| ------------ | --------- | ---------- | --- | -------- | ------------------ | --- | --- | --- | --- | --- | --- | --- | --- |
andgraphcentralitiesrequiredforthepaper.Thealgorithmicstrat-
Figure3:FDRDrivesectioninLowerManhattan[Ope21].
egytoimprovetheaestheticsduringgraphdrawingisdescribedin
| Section 4.     | This strategy | has        | been    | applied to | a set of benchmarks |     |     |     |     |     |     |     |     |
| -------------- | ------------- | ---------- | ------- | ---------- | ------------------- | --- | --- | --- | --- | --- | --- | --- | --- |
| and theresults | are           | reportedin | Section | 5.Finally, | conclusions         | are |     |     |     |     |     |     |     |
drawninSection6. hasbeenusedtodefinetheinitialpositionsforaforce-directedal-
gorithm[FR91].
2. Overview Figure 2b has been generated after relaxing the edge with the
|              |          |              |     |             |               |      | highest betweenness |     | centrality | (explained | later). | In this | case, re- |
| ------------ | -------- | ------------ | --- | ----------- | ------------- | ---- | ------------------- | --- | ---------- | ---------- | ------- | ------- | --------- |
| This section | presents | an intuitive |     | overview of | the technique | pro- |                     |     |            |            |         |         |           |
laxingmeansignoringtheedgewhencalculatingthedrawingand
posedinthispaper.Alongthepaper,wewilldealwithstraight-line
|     |     |     |     |     |     |     | adding it before | generating |     | the picture. | The relaxed | edge | can be |
| --- | --- | --- | --- | --- | --- | --- | ---------------- | ---------- | --- | ------------ | ----------- | ---- | ------ |
graphdrawings.
easilyidentifiedbythelongedgecrossingthegraph.
Graphvisualizationtechniquestrytoexploitthelocalityofthe
|     |     |     |     |     |     |     | We were | curious | about | finding the | street represented |     | by this |
| --- | --- | --- | --- | --- | --- | --- | ------- | ------- | ----- | ----------- | ------------------ | --- | ------- |
connectivityinagraph.Thehigherthelocality,thebettertheaes-
|     |     |     |     |     |     |     | global connection, |     | and we | realized that | it corresponds |     | to one of |
| --- | --- | --- | --- | --- | --- | --- | ------------------ | --- | ------ | ------------- | -------------- | --- | --------- |
thetics of the drawings, e.g., fewer edge crossings. Graphs that the sections of the FDR Drive in Lower Manhattan, as shown in
| exhibit little | locality | are difficult | to  | visualize. | In many | domains, |     |     |     |     |     |     |     |
| -------------- | -------- | ------------- | --- | ---------- | ------- | -------- | --- | --- | --- | --- | --- | --- | --- |
Fig.3.TheFDRDriveisalimited-accessparkwayforhigh-speed
| graphs represent | densely |     | connected | clusters | with a scarce | inter- |     |     |     |     |     |     |     |
| ---------------- | ------- | --- | --------- | -------- | ------------- | ------ | --- | --- | --- | --- | --- | --- | --- |
drivingacrosstheisland.
| cluster connectivity |     | represented | by  | a few global | edges. | Global |     |     |     |     |     |     |     |
| -------------------- | --- | ----------- | --- | ------------ | ------ | ------ | --- | --- | --- | --- | --- | --- | --- |
edgesactasbridgesbetweenclustersandhighlyreducetheinter- Unfortunately,thedistinctionbetweenalocalandaglobaledge
clusterdistance.However,graphdrawingalgorithmsareagnostic isnotasintuitiveasinthepreviousexample,sincelocalityisnot
totheglobalnatureofthesebridgesandtheirpresencehasanega- anattributethatcanbeeasilydiscretized.However,thereisanin-
tiveimpactinthefinaldrawing. tuitive idea behind this concept. Global (bridge-like) edges con-
tributetoreducethedistancebetweenregionsthatarefarapartin
ThisphenomenonisillustratedbytheexampleshowninFig.2.
thegraph.
| The graph | represents | the | streets of | a zone of | Lower Manhattan, |     |     |     |     |     |     |     |     |
| --------- | ---------- | --- | ---------- | --------- | ---------------- | --- | --- | --- | --- | --- | --- | --- | --- |
NewYorkCity†.Ithas248verticesand419edges.Bothpictures
Technicallyspeaking,ifwerandomlypicktwoverticesandcal-
havebeendrawnwiththesamealgorithm.Initially,aspectraldraw- culate the shortest path in the graph, the probability of visiting
ing(usingeigenvectors[Kor05])hasbeencalculated.Thisdrawing bridges is higher than the one of visiting other edges. This prop-
|     |     |     |     |     |     |     | erty is graciously | modelled |     | by the edge | betweenness |     | centrality |
| --- | --- | --- | --- | --- | --- | --- | ------------------ | -------- | --- | ----------- | ----------- | --- | ---------- |
(EBC)[LZ13].TheremovalofanedgewithhighEBChasahigh
†
Donottrytofindageographicalcorrespondencewiththereality.Graph impactintheconnectivityofthegraph,i.e.,manypairsofvertices
drawingalgorithmsignorethegeospatialdataassociatedtothegraph. havetheirshortestpathsaffected.
©2022TheAuthor(s)
ComputerGraphicsForum©2022TheEurographicsAssociationandJohnWiley&SonsLtd.

R.Higueras,P.Escofet&J.Cortadella/GraphDrawingusingEdgeRelaxation
|     | Edgecrossings |     | EdgeLength |     |     | PathContinuity |     | 3. Preliminaries |     |     |     |     |     |     |
| --- | ------------- | --- | ---------- | --- | --- | -------------- | --- | ---------------- | --- | --- | --- | --- | --- | --- |
AgraphG=(V,E)isasetVofverticesandasetEofedges,where
Bad
|     |     |     |     |     |     |     |     | eachedgee=⟨u,v⟩∈E |     | connectsu,v∈V |     | andhasanon-negative |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ----------------- | --- | ------------- | --- | ------------------- | --- | --- |
weightwuv.
Better
|     |     |     |     |     |     |     |     | Graph    | drawings          | are pictorial | representations |            | of graphs. | In this   |
| --- | --- | --- | --- | --- | --- | --- | --- | -------- | ----------------- | ------------- | --------------- | ---------- | ---------- | --------- |
|     |     |     |     |     |     |     |     | paper we | use straight-line | drawings,     |                 | where each | vertex     | is repre- |
sentedbyapointandeachedgebyastraightline.
Table1:Graphlayoutaesthetics.
|     |     |     |     |     |     |     |     | There | is a plethora | of two-dimensional |     |     | graph layout | algo- |
| --- | --- | --- | --- | --- | --- | --- | --- | ----- | ------------- | ------------------ | --- | --- | ------------ | ----- |
rithms[GFV13].Theapproachpresentedinthispapercanbecom-
EBCisaconceptusedindifferentdomains,suchasnetworksof
|     |     |     |     |     |     |     |     | bined with | any of the | algorithms | as long | as  | they are sensitive | to  |
| --- | --- | --- | --- | --- | --- | --- | --- | ---------- | ---------- | ---------- | ------- | --- | ------------------ | --- |
urbanstreets[CLP06],waterdistributionnetworks[SCL∗19]orso-
edgeweights,sincetheedgerelaxationapproachmodifiestheorig-
| cialandbiologicalnetworks[GN02].Thefactthatedgeswithhigh |     |     |     |     |     |     |     | inalweights. |     |     |     |     |     |     |
| -------------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | ------------ | --- | --- | --- | --- | --- | --- |
EBC(bridges)belongtotheshortestpathofmanypairsofvertices
contributes to detect and analyze (1) edges with high congestion We have chosen to use a combination of spectral and force-
and(2)communities. directed layout. Force-directed algorithms are good at spreading
theverticesacrossthelayout,howevertheycanbeeasilytrapped
Typically, bridges determine community boundaries [GN02]. inalocalminimumthathighlydependsontheinitialpositionof
Thisisavaluableinformationforlayingoutgraphsandimproving thevertices.Spectralmethodsaregoodatfindingrelativepositions
| their aesthetics |     | according | to the | following | rationale. | The | number |                  |     |                  |     |          |            |      |
| ---------------- | --- | --------- | ------ | --------- | ---------- | --- | ------ | ---------------- | --- | ---------------- | --- | -------- | ---------- | ---- |
|                  |     |           |        |           |            |     |        | of the vertices, | but | not at spreading | the | vertices | uniformly. | This |
ofedgecrossingsisoneofthemostimportantmetricstodetermine
isillustratedinFig.4.Thespectrallayoutshowshighcongestion
theaestheticsofagraph[Pur97].Ignoring(orrelaxing)bridgeswill
ofverticesattheboundaries,whereastheforce-directedalgorithm
haveapositiveimpactontheedgecrossingswithinthecommuni- createsamoreuniformdistribution.However,thegeneratedlayout
tiesattheexpenseofincreasingtheedgecrossingsofthebridges. haspoorquality.Byusingthespectrallayoutfortheinitialposi-
IntheexampleofFig.2,thetotalnumberofedgescrossingsis tionsofthevertices,thepictureinFig.4cisobtained.
| reduced | from 54 | to 24. | However, | the | edge crossings | of  | the FDR |     |     |     |     |     |     |     |
| ------- | ------- | ------ | -------- | --- | -------------- | --- | ------- | --- | --- | --- | --- | --- | --- | --- |
Driveincreasesfrom3to18.Themessageisclear:byincreasing
3.1. Spectraltechniques
thecrossingsofafewedges,thetotalnumberofcrossingscanbe
Spectraltechniquesusethetwolowesteigenvectors‡oftheLapla-
reduced.
|         |      |            |         |           |     |               |       | cian matrix | of the graph | (or | the two | topmost | eigenvectors | of the |
| ------- | ---- | ---------- | ------- | --------- | --- | ------------- | ----- | ----------- | ------------ | --- | ------- | ------- | ------------ | ------ |
| But not | only | the number | of edge | crossings |     | is a relevant | graph |             |              |     |         |         |              |        |
adjacencymatrix)tocalculatethecoordinatesofeveryvertex.
aesthetics.In[WPCM02],itisstatedthat:
|     |     |     |     |     |     |     |     | An interesting | property | of  | these methods |     | is that the | solution |
| --- | --- | --- | --- | --- | --- | --- | --- | -------------- | -------- | --- | ------------- | --- | ----------- | -------- |
Weintroduceamethodologyforevaluatingthecognitive
cost of graph aesthetics and we apply it to the task of is unique (up to symmetries) and does not depend on any initial
valueofthecoordinates.Spectralmethodsplacetheverticesatthe
| finding | the | shortest | paths | in spring | layout | graphs. | The |     |     |     |     |     |     |     |
| ------- | --- | -------- | ----- | --------- | ------ | ------- | --- | --- | --- | --- | --- | --- | --- | --- |
weightedcentroidofitsneighbors.Thefinalsolutionisatrade-off
resultssuggestthatafterthelengthofthepath,thetwo
betweenminimizingedgelengthsandspreadingofvertices,posed
mostimportantfactorsarecontinuityandedgecrossings.
asaminimizationproblem[Kor05].
Itisimportanttoemphasizethattheworkin[WPCM02]wasfo-
cusedonfindingcorrelationsbetweengraphaestheticsandthedif-
3.2. Force-directedtechniques
ficultyofasetofsubjectsinidentifyingtheshortestpathbetween
twovertices.Itisdebatablewhethersimilarcorrelationswouldbe In this paper, we use a force-directed algorithm in combination
obtainedforadifferenttask,e.g.,identifyingclusters.
withaspectralmethod.Force-directedalgorithmsaremostlybased
Pathcontinuityreferstotheangulardeviationofapathfroma ontheworkbyEades[Ead84],whichevolvesfromforce-directed
straightline.Continuityhasalowvalueforstraightlinesandahigh placement[QB79],atechniqueforcircuitplacement.
valueforwindingpaths. The differences between the algorithms lie in how the forces
Table 1 gives a visual illustration of the graph aesthetics used aredefined.Inthispaperweusethewell-knownFruchtermanand
in this work. We emphasize the fact that the average edge length Reingoldalgorithm[FR91].Theyproposedtocomputetheoptimal
canbeimprovedbyallowingsomeedges(typicallythedistorting distancebetweenverticesk,anddefinedanattractionforce faand
bridges)tobelengthened.Pathcontinuityisevaluatedastheaver- arepulsionforce fras
ageangledeviationfortheshortestpathofanypairofvertices. d2 −k2
|                                                      |     |     |     |     |     |     |     |     | fa(d)= |     | , fr(d)= |     |     |     |
| ---------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | ------ | --- | -------- | --- | --- | --- |
| Thealgorithmicapproachpresentedinthispaperisbasedona |     |     |     |     |     |     |     |     |        | k   |          | d   |     |     |
processthatiterativelyrelaxesbridges(edgeswithhighEBC).The
whered isthedistancebetweenvertices.Theattractiveforcesare
resultsshowsignificantimprovements,onaverage,inedgecross-
| ings and | edge | length, while | preserving |     | the path | continuity | of the |     |     |     |     |     |     |     |
| -------- | ---- | ------------- | ---------- | --- | -------- | ---------- | ------ | --- | --- | --- | --- | --- | --- | --- |
‡
shortest paths. In the example of Fig. 2, path continuity slightly Thelowestconstanteigenvectorisneglected.Thesecond(Fiedler)and
| improvesfrom48.1ºto47.5º. |     |     |     |     |     |     |     | thirdeigenvectorsareused. |     |     |     |     |     |     |
| ------------------------- | --- | --- | --- | --- | --- | --- | --- | ------------------------- | --- | --- | --- | --- | --- | --- |
©2022TheAuthor(s)
ComputerGraphicsForum©2022TheEurographicsAssociationandJohnWiley&SonsLtd.

R.Higueras,P.Escofet&J.Cortadella/GraphDrawingusingEdgeRelaxation
appliedtopairsofverticesconnectedbyanedge,whereasrepulsive σuv(e) is the number of those paths traversing the edge e. There
forcesareappliedtoanypairofvertices.Itisaniterativealgorithm alsoexistsanodevariantofthemetricwithasimilardefinition.
thatconvergeswhenonlynegligiblemovesareobservedorwhena
ThismetricwasintroducedbyLintonFreemanasameasurefor
certainnumberofiterationshasbeenexecuted.
quantifyingthecontrolofahumanonthecommunicationbetween
Thefinalresulthighlydependsontheinitialpositionofthever- other humans in a social network [Fre77]. As an intuition, edges
tices.Forthisreason,weusethespectralmethod[Kor05]topro- withahighbetweennessoftenactasabridgebetweensectionsof
videthatposition. thenetwork.Figure5representsthisideavisually.
|     |     |     |     |     |     |     | The betweenness |     | centrality | is  | also used | in the | community | de- |
| --- | --- | --- | --- | --- | --- | --- | --------------- | --- | ---------- | --- | --------- | ------ | --------- | --- |
3.3. Graphaesthetics
|     |     |     |     |     |     |     | tection problem, |     | where | the objective | is to | find | highly connected |     |
| --- | --- | --- | --- | --- | --- | --- | ---------------- | --- | ----- | ------------- | ----- | ---- | ---------------- | --- |
groupsofnodesactingascommunities.TheGirvan-Newmanalgo-
Weareinterestedindrawinggraphsthatadheretoasetofknown
rithm[GN02]isahierarchicalalgorithmbasedonthiscentrality.In
graphaesthetics:edgecrossings,meanedgelengthandpathcon-
thisperspective,themostcentraledgesareconsideredtobecon-
tinuity.Theproposedalgorithmaimsatexplicitlyimprovingthese
nectionsbetweencommunities.
aesthetics.
Reducingthemeanedgelengthandthenumberofedgescross-
4. Algorithm
| ings results | in a | better visualization |     | that | exploits | the locality of |     |     |     |     |     |     |     |     |
| ------------ | ---- | -------------------- | --- | ---- | -------- | --------------- | --- | --- | --- | --- | --- | --- | --- | --- |
theconnectivityandproduceslessuncluttereddrawings.Thiscon-
|     |     |     |     |     |     |     | The proposed | algorithm |     | exploits | the concepts |     | of centrality | and |
| --- | --- | --- | --- | --- | --- | --- | ------------ | --------- | --- | -------- | ------------ | --- | ------------- | --- |
tributestoamorefluentacquisitionofinformationfromthegraph
|     |     |     |     |     |     |     | force-directed | layout | algorithms. |     | It is designed |     | to generalize | the |
| --- | --- | --- | --- | --- | --- | --- | -------------- | ------ | ----------- | --- | -------------- | --- | ------------- | --- |
structure.
ideaofedgerelaxation,byallowingdifferentdegreesofrelaxation
todifferentedges.
Pathcontinuityisametricthatassessesaboutthestraightnessof
multi-edgepaths.Thecontinuityofapathisthesumoftheangu-
Thealgorithmiscontrolledbyfourhyperparameters:
| lar deviation | of each | vertex | in the | path, i.e., | the deviation | from a |     |     |     |     |     |     |     |     |
| ------------- | ------- | ------ | ------ | ----------- | ------------- | ------ | --- | --- | --- | --- | --- | --- | --- | --- |
straightlineofthetwoincidentedgestothevertex.Pathcontinu- • Relaxationconstant(kr):controlsthestrengthoftheedgerelax-
ityhasbeenshowntoberelevantforeasilyidentifyingtheshortest ationateachstep.
• Selectionconstant(ks):controlshowlikelyanedgecanbese-
pathsbetweenvertices.Wecomputethemeanusingthepathconti-
nuityofallshortestpathsinthegraphwithsizes3,4or5,asdone lected multiple times for relaxation. Values close to 0 tend to
in[WPCM02]. diversifytheselectionofedges,whereasvaluescloseto1allow
theselectionofanedgemultipletimes.
| The algorithm |     | proposed | in this | paper | contributes | to a tangi- |     |     |     |     |     |     |     |     |
| ------------- | --- | -------- | ------- | ----- | ----------- | ----------- | --- | --- | --- | --- | --- | --- | --- | --- |
• Maximumnumberofrelaxations(rmax):definesanupperbound
| ble reduction | of  | edge crossings | (−16.8%) |     | and mean | edge length |     |     |     |     |     |     |     |     |
| ------------- | --- | -------------- | -------- | --- | -------- | ----------- | --- | --- | --- | --- | --- | --- | --- | --- |
onthenumberofiterationsofthealgorithm.
(−13.1%),whilepreservingpathcontinuity(+0.1%).Thereduc- • Patience factor (p): defines the maximum number of iterations
| tion in edge | length | is achieved | by  | increasing | the | variance of the |     |     |     |     |     |     |     |     |
| ------------ | ------ | ----------- | --- | ---------- | --- | --------------- | --- | --- | --- | --- | --- | --- | --- | --- |
thealgorithmcanrunwithoutimprovingthegraphaesthetics.
edgelengths(+51%),thatresultsfromtherelaxationoftheedges
with high EBC. The details of these metrics will be discussed in Thesehyperparameterscanbetunedaccordingtothenatureof
Section5. thegraphs.Largervaluesofksallowthealgorithmtorelaxoneedge
|     |     |     |     |     |     |     | multiple | times, whereas |     | larger | values of | kr soften | the relaxation |     |
| --- | --- | --- | --- | --- | --- | --- | -------- | -------------- | --- | ------ | --------- | --------- | -------------- | --- |
effect.
3.4. Graphcentralities
|     |     |     |     |     |     |     | The algorithm |     | starts | by defining | the | vectors | weights | and |
| --- | --- | --- | --- | --- | --- | --- | ------------- | --- | ------ | ----------- | --- | ------- | ------- | --- |
Graphcentralitiesaremetricsthatassignanumericalvalueorrank-
|     |     |     |     |     |     |     | preference | (lines | 2 and | 3), which | represent | the | edge weights | and |
| --- | --- | --- | --- | --- | --- | --- | ---------- | ------ | ----- | --------- | --------- | --- | ------------ | --- |
ingtotheverticesoredgesofagraph,withtheobjectiveoffinding
|     |     |     |     |     |     |     | the preference | for | edges | to be | selected for | relaxation. | The | initial |
| --- | --- | --- | --- | --- | --- | --- | -------------- | --- | ----- | ----- | ------------ | ----------- | --- | ------- |
relevantorwell-positionednodeswithinanetwork.Theneedfor
layoutiscomputedusingacombinationofthespectralembedder
| finding important |     | nodes has | naturally | arisen | from | multiple disci- |                  |     |        |                |           |     |              |     |
| ----------------- | --- | --------- | --------- | ------ | ---- | --------------- | ---------------- | --- | ------ | -------------- | --------- | --- | ------------ | --- |
|                   |     |           |           |        |      |                 | and a refinement |     | with a | force-directed | algorithm |     | (see Section | 3). |
plineswithnetworkanalysis:influentialnodesinsocialnetworks,
EBCstorestheEBCofeachedge(line5).
mostrelevantpagesontheInternet,super-spreadersofadiseasein
acontactnetwork,etc.[Góm19] Thequeuemetricsisusedtomonitortheevolutionofthegraph
aestheticsateachiteration.Inourcase,wehaveusedthenumber
| Historically, | most | network | centrality | problems |     | have targeted |     |     |     |     |     |     |     |     |
| ------------- | ---- | ------- | ---------- | -------- | --- | ------------- | --- | --- | --- | --- | --- | --- | --- | --- |
ofedgecrossings.Thisinformationisimportanttodeterminethe
nodesastheelementofstudy,somostcentralitymeasuresarecom-
stoppingconditionsoftheloop.
putedfornodes.Edgemeasuresareoftenobtainedbyaggregating
the values of the connecting nodes, although some edge-specific Thecoreofthealgorithmistheloop.Ateachiteration,anew
metricsexist. edge is selected based on the betweenness and preference values
(line9).Theweightandpreferenceoftheselectededgeisupdated
Ouralgorithmusestheedgebetweennesscentrality,oneofthe
|     |     |     |     |     |     |     | (lines 10-11) | and | the layout | is  | incrementally | recomputed |     | by the |
| --- | --- | --- | --- | --- | --- | --- | ------------- | --- | ---------- | --- | ------------- | ---------- | --- | ------ |
edge-specificcentralitymeasures.Itisdefinedas
force-directedalgorithmusingthepreviouslayoutasinitialconfig-
|     |     |          |     | σuv(e) |     |     | urationandtheupdatededgeweights(line12). |     |     |     |     |     |     |     |
| --- | --- | -------- | --- | ------ | --- | --- | ---------------------------------------- | --- | --- | --- | --- | --- | --- | --- |
|     |     | c B (e)= | ∑   |        |     |     |                                          |     |     |     |     |     |     |     |
σuv
u,v∈V
|     |     |     |     |     |     |     | Finally, | the graph | aesthetics |     | are evaluated | in  | the new | layout |
| --- | --- | --- | --- | --- | --- | --- | -------- | --------- | ---------- | --- | ------------- | --- | ------- | ------ |
where σuv is the total number of shortest paths from u to v, and (numberofcrossings)andstoredinmetrics.
©2022TheAuthor(s)
ComputerGraphicsForum©2022TheEurographicsAssociationandJohnWiley&SonsLtd.

R.Higueras,P.Escofet&J.Cortadella/GraphDrawingusingEdgeRelaxation
(a)SpectralLayout. (b)Force-DirectedLayout. (c)Spectral+Force-DirectedLayout.
Figure4:Threedrawingsofurban_streets/new-york[Pei].
4.1. Complexity
TheedgebetweennessiscomputedonlyonceusingtheUlrikBran-
desalgorithm,whichisO(|V||E|)[Bra01].
|     |     |     | The time       | complexity | is      | dominated | by    | the force-directed |         | algo-  |
| --- | --- | --- | -------------- | ---------- | ------- | --------- | ----- | ------------------ | ------- | ------ |
|     |     |     | rithm computed |            | at each | iteration | (line | 12). The           | general | force- |
directedalgorithmtakesO(|V|2)tocomputerepulsiveforcesand
|     |     |     | O(|E|) for | attractive   | forces | at each                          | iteration. | Our | approach | takes |
| --- | --- | --- | ---------- | ------------ | ------ | -------------------------------- | ---------- | --- | -------- | ----- |
|     |     |     | O((n +p)n  | (|V|2)wheren |        | isthenumberofiterationsofthecon- |            |     |          |       |
|     |     |     | 1          | 2            |        | 1                                |            |     |          |       |
pisthepatiencehyperparameter
tinuousrelaxationloopatline8,
Figure5: Betweennesscentralityvaluesofverticesandedgesfor
|     |     |     | used to determine |     | the stopping | conditions, |     | and n 2 | is the number |     |
| --- | --- | --- | ----------------- | --- | ------------ | ----------- | --- | ------- | ------------- | --- |
twographs.Thediagonaledgeinthesecondgraphchangesthe
ofiterationsneededfortheforce-directedalgorithmtoreachequi-
distributionofthevalues.
|     |     |     | librium.Itcanbeseenthatbothn |     |     |     | andn | aregenerallysmall;n |     |     |
| --- | --- | --- | ---------------------------- | --- | --- | --- | ---- | ------------------- | --- | --- |
|     |     |     |                              |     |     |     | 1    | 2                   |     | 2   |
becausetheinitialpositionsofthealgorithmarebetter-thanrandom
|                                           |     |     | intermsofequilibrium,andn |     |     | isshownempiricallyinSection5. |     |     |     |     |
| ----------------------------------------- | --- | --- | ------------------------- | --- | --- | ----------------------------- | --- | --- | --- | --- |
| Algorithm1:GraphDrawingwithEdgerelaxation |     |     |                           |     |     | 1                             |     |     |     |     |
Input :AgraphGandthehyperparameterskr,ks,rmax,p. The efficiency of the general force-directed algorithm can be
Output:Agraphlayout. improved by avoiding the quadratic complexity of computing
|     |     |     | the repulsive | forces. | By  | using | a technique | inspired | in  | the n- |
| --- | --- | --- | ------------- | ------- | --- | ----- | ----------- | -------- | --- | ------ |
1 begin
|                     |                 |     | body simulation |     | [BH86], | the the | repulsive | forces can | be approx- |     |
| ------------------- | --------------- | --- | --------------- | --- | ------- | ------- | --------- | ---------- | ---------- | --- |
| weights←[1,1,...,1] | /* edge weights | */  |                 |     |         |         |           |            |            |     |
2
preference←[1,1,...,1] /* edge preference */ imated by considering only the neighboring nodes. This tech-
| 3   |     |     |     |     |     |     |     |     |     | |V|2 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ---- |
layout←InitialLayout(G) nique reduces the computation of repulsive forces from to
4
|     |     |     | |V|log|V|, | and would | change | the | complexity | of our | algorithm | to  |
| --- | --- | --- | ---------- | --------- | ------ | --- | ---------- | ------ | --------- | --- |
5 EBC←ComputeEdgeBetweenness(G)
|             |                |     | O((n +p)n | (|V|log|V|). |     |     |     |     |     |     |
| ----------- | -------------- | --- | --------- | ------------ | --- | --- | --- | --- | --- | --- |
| 6 metrics←∅ | /* empty queue | */  | 1         | 2            |     |     |     |     |     |     |
metrics.push(NumberCrossings(G,layout))
7
| while¬StopCondition(metrics,rmax,p)do |     |     | 5. Experiments |     |     |     |     |     |     |     |
| ------------------------------------- | --- | --- | -------------- | --- | --- | --- | --- | --- | --- | --- |
8
e∗←argmaxe{EBC[e]·preference[e]}
9
preference[e∗]←preference[e∗]·ks To evaluate the quality of the results produced by the algorithm
10
weights[e∗]←weights[e∗]·kr onreal-worldgraphs,wedesignedanexperimentalsetuptoreport
11
thegraphaestheticsofthedrawingsbeforeandafterapplyingthe
12 layout←ForceDirected(G,layout,weights)
relaxation.Thissectiondescribestheexperimentsanddiscussesthe
metrics.push(NumberCrossings(G,layout))
| 13  |     |     | results. |     |     |     |     |     |     |     |
| --- | --- | --- | -------- | --- | --- | --- | --- | --- | --- | --- |
return :
layout
|     |     |     | All the | examples, | programs | and | scripts | are publicly | available |     |
| --- | --- | --- | ------- | --------- | -------- | --- | ------- | ------------ | --------- | --- |
at[Gra21],adheringtotheOpenScienceprinciplesandenabling
thefindabilityandreproducibilityofresults.
Thealgorithmwasrunoveradatasetofgraphsusingdifferent
Theloopstopswhenone(orboth)ofthetwoconditionsisas-
serted: values of the hyperparameters. To avoid overfitting and an inten-
|     |     |     | tionally biased | report | of  | results, | the dataset | was | designed | using |
| --- | --- | --- | --------------- | ------ | --- | -------- | ----------- | --- | -------- | ----- |
• thenumberofiterationsisexceeded(greaterthanrmax),or graphsfromdifferentdomainsanddifferentproperties.Theselec-
• thelastpmetricshavenotshownanyimprovement. tionofthedatasetisdiscussedinSection5.1.
Thepatiencefactorpisusedtoavoidanearlystopatalocalmini-
Thespecificvaluesforthehyperparametersofthealgorithmare
| mum. |     |     | presentedinTable2. |     |     |     |     |     |     |     |
| ---- | --- | --- | ------------------ | --- | --- | --- | --- | --- | --- | --- |
©2022TheAuthor(s)
ComputerGraphicsForum©2022TheEurographicsAssociationandJohnWiley&SonsLtd.

R.Higueras,P.Escofet&J.Cortadella/GraphDrawingusingEdgeRelaxation
| Relaxationconstant(kr) |     |     | 0.025,0.05,0.1,0.2,0.3 |                      |     |     |     |     |     |     |     |     |     |     |
| ---------------------- | --- | --- | ---------------------- | -------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Selectionconstant(ks)  |     |     |                        | 0.0,0.05,0.1,0.5,0.9 |     |     |     |     |     |     |     |     |     |     |
| Max.iterations(rmax)   |     |     |                        |                      |     | 100 |     |     |     |     |     |     |     |     |
| Patiencefactor(p)      |     |     |                        |                      |     | 20  |     |     |     |     |     |     |     |     |
Table2:Hyperparametersofthealgorithm.
Figure7: Differenceinpercentageoftheoriginalandtherelaxed
layoutforallthegraphs(kr=0.1,ks=0.05).
Figure6:Numberofgraphspertag.
• Multigraphsandtemporalgraphs.
• Directedgraphs.
| The drawing |     | was generated | by Fruchterman-Reingold’s |     |     | force- |     |     |     |     |     |     |     |     |
| ----------- | --- | ------------- | ------------------------- | --- | --- | ------ | --- | --- | --- | --- | --- | --- | --- | --- |
• Graphswithlessthan50ormorethan1000edges.
directedalgorithm[FR91],withtheonlymodificationofforcinga
• Graphswhoseinitialdrawinghadnoedgecrossings.
minimumdistancebetweennodes.Thismethodissimpleandhasa
goodperformance,buthasthewell-knownlimitationofgenerating
Somepreprocessingwasappliedtothegraphstocircumventthe
badlayoutswhenthegraphhasmorethanoneconnectedcompo-
|     |     |     |     |     |     |     | limitations | of the | layout | algorithm. | Self-loops | were | removed, | as  |
| --- | --- | --- | --- | --- | --- | --- | ----------- | ------ | ------ | ---------- | ---------- | ---- | -------- | --- |
nent.Forthisreason,weenforcedallthegraphstobeconnected. they are impossible to represent in a straight-line graph drawing.
|     |     |     |     |     |     |     | To ensure | connectivity, |     | only the | largest | connected | component | of  |
| --- | --- | --- | --- | --- | --- | --- | --------- | ------------- | --- | -------- | ------- | --------- | --------- | --- |
TheexperimentswererunusingthealgorithmsoftheNetworkX
|                  |     |                  |     |               |     |     | each network | was | considered. |     | Furthermore, | if the | original | graph |
| ---------------- | --- | ---------------- | --- | ------------- | --- | --- | ------------ | --- | ----------- | --- | ------------ | ------ | -------- | ----- |
| library [HSS08]: |     | spectral_layout, |     | spring_layout |     | and |              |     |             |     |              |        |          |       |
edge_betweenness_centrality. includededgeweightsorattributes,theywereignored.
Thefinaldatasetconsistedof73graphswith11differenttags.
| For an   | apple-to-apple |               | comparison | of the edge   | lengths | of the    |          |           |        |           |     |           |      |           |
| -------- | -------------- | ------------- | ---------- | ------------- | ------- | --------- | -------- | --------- | ------ | --------- | --- | --------- | ---- | --------- |
|          |                |               |            |               |         |           | Figure 6 | shows the | amount | of graphs | in  | each tag. | Note | that only |
| drawings | (original      | and relaxed), | the        | pictures were | scaled  | to fit in |          |           |        |           |     |           |      |           |
tagswithatleast3graphswereconsidered.Tagswerenotmutually
aunit(1×1)boundingbox.Notethatedgecrossingsandpathcon-
exclusive,i.e.,agraphcouldbeassignedtomultipletags.
tinuityarescaling-independentmetrics.
5.2. Results
5.1. Dataset
|     |     |     |     |     |     |     | Figure 7 | summarizes | the | results | of the | experiments. | The | values |
| --- | --- | --- | --- | --- | --- | --- | -------- | ---------- | --- | ------- | ------ | ------------ | --- | ------ |
Thedatasetwasdesignedwiththeobjectiveofincludingavaried
|               |     |          |                 |             |     |           | kr=0.1    | and ks=0.05 | were    | selected,   |      | as they were | the         | ones that |
| ------------- | --- | -------- | --------------- | ----------- | --- | --------- | --------- | ----------- | ------- | ----------- | ---- | ------------ | ----------- | --------- |
| set of graphs | in  | terms of | size, structure | and domain. | To  | this end, |           |             |         |             |      |              |             |           |
|               |     |          |                 |             |     |           | delivered | the best    | results | on average. | Each | line         | corresponds | to a      |
weusedtheonlinenetworkrepositoryNetzschleuder[Pei],which
differentgraph,sortedindecreasingorderofedgecrossingreduc-
includesnetworksfrommultiplesources.Alongwiththenetwork
tion.
structuraldata,eachgraphisassignedasetoftagsthatdetermine
thenatureofthedata.Someofthesetagsare:social,transportation, Overall,thenumberofcrossingsisreducedinallgraphsexcept
chemical,etc. forfour(lowerrows),andthemeannumberofreducedcrossingsis
16.8%.
AsofNovember24,2021,theNetzschleuderrepositorycontains
161,282networksfrom274differentdatasets.Tolimitthescopeof In addition to the edge crossings, the mean edge length is de-
theexperimentswithoutloosingvariability,wedefinedsomefilter- creasedinthemajorityofthelayouts(-13.1%onaverage).Asex-
ingcriteria.Thecriteriaweredefinedonlytoreducetheamountof pected, this decrease comes with an increase of the edge length
graphs,sotherearenoexpecteddifferencesinthealgorithmout- variance(+51%onaverage).Anincreaseinvariance(lessunifor-
come.Theexcludedgraphswerethefollowing: mity) is generally not desired, but it implies a positive impact in
©2022TheAuthor(s)
ComputerGraphicsForum©2022TheEurographicsAssociationandJohnWiley&SonsLtd.

R.Higueras,P.Escofet&J.Cortadella/GraphDrawingusingEdgeRelaxation
Figure8: Resultsforallgraphsusingdifferenthyperparameters. Figure9: Averageresultsbycategory.
our case. This effect is directly caused by the relaxation process,
metric.ThefactthatTransportandRoadsusuallyrepresentmaps
thatintentionallylengthensafewedgesinthegraphtoshortenthe
withquasi-planar2Drepresentationsmightbethereasonwhythe
overalledgelength.
resultsinedgecrossingsaresonotable.Ontheotherhand,theim-
Regardingthemeanpathcontinuity,thereisnoclearadvantage provementsonedgelengtharenegligible.Furtherinvestigationis
ordisadvantagewhenusingourmethod.Theexperimentshowsa requiredinthisdomain.
negligibleincreaseof0.1%.
Itisspeciallyinterestingtointerprettheresultsofthelastrow
Regardingruntime,therelaxationalgorithmalwaysstoppedbe- of Table 4. In case the best hyperparameters for each individual
forereachingrmaxiterations,exceptinonecase.Themedianvalue graphcouldhavebeenguessedinadvance,furtherimprovements
required to find the best layout was 13 iterations§. This indicates couldhavebeenobtained.Thisrowindicatesthatthereismargin
thatthenumberofrelaxededgesisusuallysmall. for improvement if more information could be acquired from the
structureofthegraph.Thechallenge,forfuturework,istodiscover
Table3showsthedrawingsofsomegraphsbeforeandafterre-
whichinformationcanberelevant.
laxation.Allofthemshowsignificantreductionsinedgecrossings.
Itisalsointerestingtoobservethatedgerelaxationcontributesto
a slightly better distinction of clusters. The two most remarkable
5.4. Resultsarenotalwaysthatnice:futurework
examplesarefootballandirvine2,inwhichtheseparation
betweenclustersismorepronouncedafterrelaxation. In this section, we simply want to emphasize the fact that graph
aestheticsare not always well correlatedwith thesubjective con-
ceptofbeauty.Eventhoughthenumberofedgecrossingsandthe
5.3. Hyperparametersanddomains
meanedgelengthsarereduced,anexcessiverelaxationofcertain
Figure 8 shows the results, in reduced edge crossings, when us- edgesmayleadtoundesiredresults.Wehaveidentifiedtwopartic-
ing the same pair of values for kr and ks in all graphs. The best ularproblemsevaluatingthegeneratedlayouts.
performanceisobtainedwithstrongrelaxations(lowvaluesofkr).
In the first place, we found out that there are graphs including
However,arelaxingfactorclosetozeromayresultinover-relaxed
edgeswithhighvaluesofbetweennessthatdonotneedrelaxation.
edgesinthelayout.
That is to say, the topology of those graphs provokes the force-
Furthermore,itisshownthatinmostcasesthereisnoneedto directedalgorithmtoover-relaxsomeedgeswithoutimprovingthe
have too much diversity, as lower diversity factors give the best layout.OneexampleofthiseffectisshowninFig.10.
results. This means that relaxing the selected edges only once is
Theotherproblemweidentifiedisappreciatedinthelayoutin
oftensufficient.
Fig.11.Insomecases,ourmethodcorrectlyrelaxesanedge,but
We also observed that the hyperparameters and the results are itseffectisamplifiedbyspecialfeaturesofthegraph(forexample,
sensitive to the category of the graphs used in the experiments. havingextremelydensepartsgeneratingstrongrepulsiveforces).
Figure9showsthatsometags,suchasTransportationandRoads,
highlybenefitfromourmethod,whereasotheroneslikeChemical Webelieveedgebetweennessisagoodguidanceforedgerelax-
andSpatialpresentedamoremodestimprovementinthecrossings ation,butitmayneedtobecombinedwithothergraphmetricsand
centralities to better capture the concept of "bridge". Further in-
vestigationisrequiredtoavoidtheseoutliers.Wealsobelievethat
§ Thepatiencefactorphastobeaddedtoaccountforthetotalnumberof thisinvestigationwillevencontributetoimprovethegoodresults
executediterations. alreadyobtainedformostofthegraphs.
©2022TheAuthor(s)
ComputerGraphicsForum©2022TheEurographicsAssociationandJohnWiley&SonsLtd.

R.Higueras,P.Escofet&J.Cortadella/GraphDrawingusingEdgeRelaxation
Graph Originallayout RelaxedLayout
Graph: football
Size: 115nodes,613edges
Tags: Social
Crossings: 5430→4854(-14.3%)
Edgelen.: -11.05%
Path.cont.: -1.41%
Graph: london_transport
Size: 369nodes,430edges
Transportation
Tags:
Multilayer
Crossings: 64→37(-42.2%)
Edgelen.: -1.80%
Path.cont.: -0.04%
Graph: celegans...
_interactomes/BPmaps
Size: 345nodes,400edges
Tags: Biological
Crossings: 162→105(-35.2%)
Edgelen.: -17.40%
Path.cont.: 1.52%
Graph: urban_streets/irvine2
Size: 178nodes,189edges
Roads
Tags:
Transportation
Crossings: 6→0(-100%)
Edgelen.: -10.28%
Path.cont.: -1.56%
Table3: Someexamplesoforiginalandrelaxedlayouts.
(a)BeforeRelaxation (b)AfterRelaxation (a)Beforerelaxation (b)Afterrelaxation
Figure10:Not-so-nicelayout(zebras). Figure11:Not-so-nicelayout
(ugandan_village/health-advice_14).
Metricsafterrelaxation
Numberofcrossings: -17.4% Metricsafterrelaxation
Meanedgelength: -23.4%. Numberofcrossings: -29.2%
Edgelengthvariance: +1.9% Meanedgelength: -34.5%.
Meanpathcontinuity: +14.8% Edgelengthvariance: +62.8%
Meanpathcontinuity: +1.8%
©2022TheAuthor(s)
ComputerGraphicsForum©2022TheEurographicsAssociationandJohnWiley&SonsLtd.

R.Higueras,P.Escofet&J.Cortadella/GraphDrawingusingEdgeRelaxation
| Graph     | Hyperpar. |     |        | Edge   | Edge   | Path  |     | References                                          |          |        |           |          |            |          |
| --------- | --------- | --- | ------ | ------ | ------ | ----- | --- | --------------------------------------------------- | -------- | ------ | --------- | -------- | ---------- | -------- |
| category  | ks        | kr  |        | cross. | length | cont. |     |                                                     |          |        |           |          |            |          |
|           |           |     |        |        |        |       |     | [BETT99]                                            | BATTISTA | G. D., | EADES P., | TAMASSIA | R., TOLLIS | I. G.:   |
|           | 0.05      | 0.1 |        |        |        |       |     | GraphDrawing:AlgorithmsfortheVisualizationofGraphs. |          |        |           |          |            |          |
| Allgraphs |           |     | -16.8% |        | -13.1% | +0.1% |     |                                                     |          |        |           |          |            | Prentice |
Hall,1999.1
| Social | 0.05 | 0.1 | -13.1% |     | -16.2% | +0.1% |     |     |     |     |     |     |     |     |
| ------ | ---- | --- | ------ | --- | ------ | ----- | --- | --- | --- | --- | --- | --- | --- | --- |
Offline 0.05 0.1 -12.1% -16.0% +0.2% [BH86] BARNESJ.,HUTP.:AhierarchicalO(NlogN)force-calculation
Multilayer 0.00 0.2 -12.4% -15.9% -1.5% algorithm.Nature324,6096(Dec1986),446–449.5
Transport 0.90 0.3 -40.4% -1.0% -0.8% [Bra01] BRANDESU.:Afasteralgorithmforbetweennesscentrality.The
JournalofMathematicalSociology25,2(2001),163–177.5
| Roads      | 0.90 | 0.3 | -40.6% |     | -1.5%  |       | -0.5% |            |                                         |                |     |                  |     |               |
| ---------- | ---- | --- | ------ | --- | ------ | ----- | ----- | ---------- | --------------------------------------- | -------------- | --- | ---------------- | --- | ------------- |
|            |      |     |        |     |        |       |       | [BRSG07]   | BENNETTC.,RYALLJ.,SPALTEHOLZL.,GOOCHA.: |                |     |                  |     | The           |
| Biological | 0.05 | 0.1 | -14.9% |     | -12.1% | +0.4% |       |            |                                         |                |     |                  |     |               |
|            |      |     |        |     |        |       |       | Aesthetics | of Graph                                | Visualization. |     | In Computational |     | Aesthetics in |
| Spatial    | 0.10 | 0.3 | -10.6% |     | -0.7%  |       | -0.2% |            |                                         |                |     |                  |     |               |
Graphics,Visualization,andImaging(2007),CunninghamD.W.,Meyer
| Chemical | 0.10 | 0.3 | -10.6% |     | -0.7% |     | -0.1% |     |     |     |     |     |     |     |
| -------- | ---- | --- | ------ | --- | ----- | --- | ----- | --- | --- | --- | --- | --- | --- | --- |
G.,NeumannL.,(Eds.),TheEurographicsAssociation.1
| Affiliation | 0.05 | 0.1 | -10.2% |     | -18.2% |     | -0.4% |                                      |     |     |     |     |                      |     |
| ----------- | ---- | --- | ------ | --- | ------ | --- | ----- | ------------------------------------ | --- | --- | --- | --- | -------------------- | --- |
|             |      |     |        |     |        |     |       | [CLP06] CRUCITTIP.,LATORAV.,PORTAS.: |     |     |     |     | Centralitymeasuresin |     |
0.05 0.1
Fictional -32.2% -18.8% -0.8% spatialnetworksofurbanstreets.Phys.Rev.E73(Mar2006),036125.3
| Animal    | 0.50 | 0.025 | -15.4% |     | -46.5% | +31.3% |     |                          |     |                            |              |     |                    |     |
| --------- | ---- | ----- | ------ | --- | ------ | ------ | --- | ------------------------ | --- | -------------------------- | ------------ | --- | ------------------ | --- |
|           |      |       |        |     |        |        |     | [Ead84] EADESP.:         |     | Aheuristicforgraphdrawing. |              |     | CongressusNumer-   |     |
| Allgraphs | ∗    | ∗     | -20.3% |     | -16.8% | +1.9%  |     | antium42(1984),149–160.3 |     |                            |              |     |                    |     |
|           |      |       |        |     |        |        |     | [FR91] FRUCHTERMAN       |     | T.                         | M., REINGOLD | E.  | M.: Graphdrawingby |     |
Table4:Besthyperparametersbycategory.Lastrowshowsthe
|     |     |     |     |     |     |     |     | force-directed | placement. |     | Software: | Practice | and experience | 21, 11 |
| --- | --- | --- | --- | --- | --- | --- | --- | -------------- | ---------- | --- | --------- | -------- | -------------- | ------ |
resultwhenthebesthyperparametersareusedforeachindividual
(1991),1129–1164.1,2,3,6
graph. [Fre77] FREEMANL.C.: Asetofmeasuresofcentralitybasedonbe-
tweenness.Sociometry(1977),35–41.4
|     |     |     |     |     |     |     |     | [GFV13]                                                      | GIBSON | H., FAITH | J., VICKERS |     | P.: A survey | of two- |
| --- | --- | --- | --- | --- | --- | --- | --- | ------------------------------------------------------------ | ------ | --------- | ----------- | --- | ------------ | ------- |
|     |     |     |     |     |     |     |     | dimensionalgraphlayouttechniquesforinformationvisualisation. |        |           |             |     |              | In-     |
formationVisualization12,3-4(2013),324–357.3
6. Conclusions
|     |     |     |     |     |     |     |     | [GN02] GIRVAN              | M., | NEWMAN | M. E.                             | J.: Communitystructureinso- |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | -------------------------- | --- | ------ | --------------------------------- | --------------------------- | --- | --- |
|     |     |     |     |     |     |     |     | cialandbiologicalnetworks. |     |        | ProceedingsoftheNationalAcademyof |                             |     |     |
We have presented the idea of relaxing edges to obtain a better Sciences99,12(2002),7821–7826.3,4
| pictorial | representation | of  | a graph. | We have | discovered |     | that the |         |                                                      |     |     |     |     |     |
| --------- | -------------- | --- | -------- | ------- | ---------- | --- | -------- | ------- | ---------------------------------------------------- | --- | --- | --- | --- | --- |
|           |                |     |          |         |            |     |          | [Góm19] | GÓMEZS.:Centralityinnetworks:Findingthemostimportant |     |     |     |     |     |
presence of some edges in the graph have a large and negative nodes. InBusinessandConsumerAnalytics:NewIdeas,MoscatoP.,
deVriesN.J.,(Eds.).Springer,2019,pp.401–433.2,4
| impact on | the final | layout | using force-directed |     | algorithms. |     | Those |     |     |     |     |     |     |     |
| --------- | --------- | ------ | -------------------- | --- | ----------- | --- | ----- | --- | --- | --- | --- | --- | --- | --- |
edges,whichtendtoactas"bridges"betweencommunitiesofthe [Gra21] Graph drawing with edge relaxation, 2021.
https://github.com/raulhigueras/
| graph,produceundesireddistortionswhentryingtoapproachthe |     |     |     |     |     |     |     | URL: |     |     |     |     |     |     |
| -------------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | ---- | --- | --- | --- | --- | --- | --- |
graph-drawing-edge-relaxation.5,9
connectedcommunities.Thesedistortionsoftenresultincluttered
drawingswithaconsiderableamountofunneedededgecrossings. [HSS08] HAGBERGA.A.,SCHULTD.A.,SWARTP.J.:Exploringnet-
workstructure,dynamics,andfunctionusingNetworkX.InProceedings
ofthe7thPythoninScienceConference(SciPy2008)(Aug.2008),Varo-
| Furthermore, | we  | have | also discovered |     | that by | lowering | the |     |     |     |     |     |     |     |
| ------------ | --- | ---- | --------------- | --- | ------- | -------- | --- | --- | --- | --- | --- | --- | --- | --- |
quauxG.,VaughtT.,,MillmanJ.,(Eds.),pp.11–15.6
| strength | of the attractive | forces | of  | those | edges (a.k.a. | relaxing), |     |     |     |     |     |     |     |     |
| -------- | ----------------- | ------ | --- | ----- | ------------- | ---------- | --- | --- | --- | --- | --- | --- | --- | --- |
force-directedalgorithmscangeneratebetterlayouts,speciallyin [Kor05] KORENY.:Drawinggraphsbyeigenvectors:theoryandpractice.
terms of edge crossings and lengths. This improvement comes at Computers&MathematicswithApplications49(062005),1867–1888.
1,2,3,4
theexpenseofworseningthemetricsoftherelaxededges(increas-
|     |     |     |     |     |     |     |     | [LZ13] LU | L., ZHANG | M.: | Edgebetweennesscentrality. |     |     | InEncyclo- |
| --- | --- | --- | --- | --- | --- | --- | --- | --------- | --------- | --- | -------------------------- | --- | --- | ---------- |
ingtheircrossingsandlength).
|     |     |     |     |     |     |     |     | pedia of | Systems | Biology, | Dubitzky W., | Wolkenhauer | O., | Cho K.-H., |
| --- | --- | --- | --- | --- | --- | --- | --- | -------- | ------- | -------- | ------------ | ----------- | --- | ---------- |
YokotaH.,(Eds.).SpringerNewYork,2013,pp.647–648.2
Inordertotestourhypothesis,wehaveproposedanalgorithm
|     |     |     |     |     |     |     |     | [Ope21] OPENSTREETMAP |     |     | CONTRIBUTORS: |     | Planet dump | retrieved |
| --- | --- | --- | --- | --- | --- | --- | --- | --------------------- | --- | --- | ------------- | --- | ----------- | --------- |
andanexperimentwithavarieddatasetofrealgraphs.Addition-
|                                                         |     |     |     |     |     |     |     | from https://planet.osm.org |     |     | . https://www.openstreetmap. |     |     |     |
| ------------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | --------------------------- | --- | --- | ---------------------------- | --- | --- | --- |
| ally,wehaveproposedamethodforidentifyingtheedgestorelax |     |     |     |     |     |     |     | org,2021.2                  |     |     |                              |     |     |     |
basedontheedgebetweennesscentrality.
|     |     |     |     |     |     |     |     | [Pei] PEIXOTOT.D.P.:Netzschleudernetworkcatalogue,repositoryand |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --------------------------------------------------------------- | --- | --- | --- | --- | --- | --- |
centrifuge.URL:https://networks.skewed.de/.2,5,6
Theresultsoftheexperimentsshowthat,formostofthegraphs,
|            |           |     |            |     |               |     |         | [Pur97] PURCHASEH.C.:Whichaesthetichasthegreatesteffectonhu- |     |     |     |     |     |     |
| ---------- | --------- | --- | ---------- | --- | ------------- | --- | ------- | ------------------------------------------------------------ | --- | --- | --- | --- | --- | --- |
| our method | confirmed | the | hypothesis | on  | the reduction |     | of edge |                                                              |     |     |     |     |     |     |
manunderstanding?InGraphDrawing97(1997),BattistaG.D.,(Ed.),
| crossings | and the mean | edge | length, | while | maintaining | the | mean |     |     |     |     |     |     |     |
| --------- | ------------ | ---- | ------- | ----- | ----------- | --- | ---- | --- | --- | --- | --- | --- | --- | --- |
vol.1353ofLectureNotesinComputerScience,Springer,pp.248–261.
pathcontinuity.
3
|     |     |     |     |     |     |     |     | [QB79] QUINN | N., | BREUER | M.: Aforceddirectedcomponentplace- |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ------------ | --- | ------ | ---------------------------------- | --- | --- | --- |
Evaluatingtheresults,wehavealsofoundoutthatnotallthere-
mentprocedureforprintedcircuitboards.IEEETransactionsonCircuits
sultsweresatisfactory.Oneofthemainlimitationsisthattheedge
andsystems26,6(1979),377–388.3
| betweenness | is just | an approximation |     | of the | concept | of "bridge", |     |          |        |               |        |          |     |             |
| ----------- | ------- | ---------------- | --- | ------ | ------- | ------------ | --- | -------- | ------ | ------------- | ------ | -------- | --- | ----------- |
|             |         |                  |     |        |         |              |     | [SCL∗19] | SIMONE | A., CILIBERTI | F. G., | LAUCELLI | D.  | B., BERARDI |
andfailsincapturingallthecomplexityofthedefinition.Asfuture L.,GIUSTOLISIO.: Edgebetweennessforwaterdistributionnetworks
work,webelievethatabettercharacterizationofthetargetedges domainanalysis.JournalofHydroinformatics22,1(082019),121–131.
| couldimproveevenmorethegeneratedlayouts. |     |     |     |     |     |     |     | 3        |                                           |     |     |     |     |     |
| ---------------------------------------- | --- | --- | --- | --- | --- | --- | --- | -------- | ----------------------------------------- | --- | --- | --- | --- | --- |
|                                          |     |     |     |     |     |     |     | [WPCM02] | WAREC.,PURCHASEH.,COLPOYSL.,MCGILLM.:Cog- |     |     |     |     |     |
Finally,weprovidearepositorysothattheinterestedreaderscan nitivemeasurementsofgraphaesthetics. InformationVisualization1,2
dotheirownexperimentswiththedataset[Gra21]. (2002),103–110.1,3,4
©2022TheAuthor(s)
ComputerGraphicsForum©2022TheEurographicsAssociationandJohnWiley&SonsLtd.
